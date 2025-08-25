# Real Time Eye Tracker using a Kalman Filter
# started: 20-Mar-2025
# last edited: 15-May-2025
# by: dcaro, Tecnológico de Monterrey, BRAIN.

from socket import *
from struct import *
from RDA import *
import numpy as np
import pyautogui as pg
import subprocess
import json
import threading
import queue
import matplotlib.pyplot as plt
from scipy import signal
from win32api import GetSystemMetrics
import time
import ctypes
from dcaro_KF import KF2
from tensorflow.keras.models import load_model                       # type: ignore
from scipy.signal import savgol_filter

user32 = ctypes.windll.user32
def dcaro_moveTo(x_pos: int, y_pos: int) -> None:
    user32.SetCursorPos(x_pos, y_pos)

def ET4_3():
    calibration_results = subprocess.run(
        ['python','dcaro_calibration.py'],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True)

    if calibration_results.returncode == 0:
        output_data = json.loads(calibration_results.stdout)
        h_true = output_data["h_true"]
        v_true = output_data["v_true"]
        double_blinks = output_data["double_blinks"]
        print("Calibration successful")
    else:
        print("Error:", calibration_results.stderr)
    
    return (h_true, v_true, double_blinks)

ET4_3_queue = queue.Queue()
def run_animation():
    result = ET4_3()
    ET4_3_queue.put(result)


#_______________________________________________________________________________________________
# 0. Generalities
# General parameters
fs = 250
window_size = 300 # At original 1000 Hz
pg.FAILSAFE = False
pg.PAUSE = 0
lo = 0.1
hi = 40
width = GetSystemMetrics(0)
height = GetSystemMetrics(1)
b, a = signal.butter(4, [lo, hi], btype='band', fs=1000)
move_factor = 200 
saved_x = width // 2
saved_y = height // 2

my_model = load_model('Simplest4_01_May.keras')
my_model.summary()

#_______________________________________________________________________________________________
# 1. Start the TCP/IP connection
con = socket(AF_INET, SOCK_STREAM)

# Do ipconfig in powershell and then use WSL vEthernet IP -dcaro
con.connect(("172.27.192.1", 51244))

# Loop parameters
finish = False
calibration_done = False
first_start = True
first_results = True
my_win = []
lastBlock = -1

#_______________________________________________________________________________________________
# 2. Main Loop       
while not finish:
    raw_header = RecvData(con, 24)
    (id1, id2, id3, id4, msgsize, msgtype) = unpack('<llllLL', raw_header)
    rawdata = RecvData(con, msgsize - 24)
    if msgtype == 1:
        (channelCount, samplingInterval, resolutions, channelNames) = GetProperties(rawdata)
        lastBlock = -1
        print("Start")
        print("Number of channels: " + str(channelCount))
        print("Sampling interval: " + str(samplingInterval))
        print("Resolutions: " + str(resolutions))
        print("Channel Names: " + str(channelNames))
    
    elif msgtype == 4:
        (block, points, markerCount, data, markers) = GetData(rawdata, channelCount)
        if lastBlock != -1 and block > lastBlock + 1:
            print("*** Overflow with " + str(block - lastBlock) + " datablocks ***" )
        lastBlock = block

        my_win.extend(data) 
        my_window = np.array(my_win)
        my_window = my_window.reshape(-1, channelCount)
        my_window = my_window[:,:4].T

        if not(calibration_done):
            if first_start:
                ET4_3_thread = threading.Thread(target=run_animation, daemon=True)
                print('Staring calibration...')
                dcaro_moveTo(width, height)
                ET4_3_thread.start()
                first_start = False

            if not ET4_3_queue.empty():
                calibration_done = True
                test_id = my_window.shape[1]

        if calibration_done:
            if first_results:
                ET4_3_thread.join()
                h_true, v_true, double_blinks = ET4_3_queue.get()
                h_true, v_true, double_blinks = np.array(h_true), np.array(v_true), np.array(double_blinks)

                # Bandpass filter (0.1 - 40 Hz)
                my_window = signal.filtfilt(b, a, my_window, axis=1)

                # Common Average Reference
                my_reference = my_window.mean(axis=0)
                my_window = my_window - my_reference

                # Drop unnecessary samples
                end_id = (test_id - 1100) // 4
                train_size = h_true.shape[0]
                my_window = my_window[:, end_id - train_size: end_id]
                my_coords = Y_train[:, 0:2]

                # Standardizing
                mu = np.mean(my_window, axis=1)
                sigma = np.std(my_window, axis=1)
                my_window = (my_window - mu[:, np.newaxis]) / sigma[:, np.newaxis]

                # Create bidirectional channels
                horizontal = my_window[0, :] - my_window[1, :]
                vertical = my_window[2, :] - my_window[3, :]

                print('Movement tresholds created :)')
                subprocess.Popen(['python', 'dcaro_Overlay.py'])
                print('Cursor overlay active now.')
                first_results = False
         
        if my_window.shape[1] > window_size and not(first_results):
            start = time.time()

            # Drop unnecessary samples
            my_window = my_window[:, -window_size:]

            # Bandpass filter (0.1 - 40 Hz)
            my_window = signal.filtfilt(b, a, my_window, axis=1)

            # Common Average Reference
            my_reference = my_window.mean(axis=0)
            my_window = my_window - my_reference

            # Standardizing
            my_window = (my_window - mu[:, np.newaxis]) / sigma[:, np.newaxis]

            # Create bidirectional channels
            horizontal = my_window[0, :] - my_window[1, :]
            vertical = my_window[2, :] - my_window[3, :]

            # Add new NN
            my_window = my_window.T
            my_window = np.expand_dims(my_window, axis=0)
            pred_right, pred_left, pred_up, pred_down, pred_blinks = my_model.predict(my_window)
            predictions = np.concatenate([pred_right, pred_left, pred_up, pred_down, pred_blinks], axis=-1)
            predictions = predictions[0]
            predictions = predictions.T

            H = predictions[0, :] - predictions[1, :]
            V = predictions[2, :] - predictions[3, :]
            H_smooth = savgol_filter(H, window_size, 6, axis=0)
            V_smooth = savgol_filter(V, window_size, 6, axis=0)
            tresh = 0.75
            x_moves = np.where(H_smooth > tresh, 1, np.where(H_smooth < -tresh, -1, 0))
            y_moves = np.where(V_smooth > tresh, 1, np.where(V_smooth < -tresh, -1, 0))

            x_moves = x_moves[::4]
            y_moves = y_moves[::4]

            # Cursor position
            x_pos = np.cumsum(x_moves) / fs
            y_pos = np.cumsum(y_moves) / fs

            # Scale to screen size
            x_coord = move_factor * x_pos
            y_coord = move_factor * y_pos

            x_coord = x_coord + saved_x
            y_coord = y_coord + saved_y

            # Finally move the cursor
            for i in range(x_coord.shape[0]):
                dcaro_moveTo(round(x_coord[i]), round(y_coord[i]))
                time.sleep(0.0034) # 250 Hz

            saved_x = x_coord[-1]
            saved_y = y_coord[-1]
            my_win = []
            my_window = []

            end = time.time()
            print(f"Execution time: {end - start:.4} seconds.")

    elif msgtype == 3:
        print("Stop")
        finish = True

con.close()