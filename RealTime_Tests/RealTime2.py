# This is me trying to connect the LiveAmp with a PC. 
# started: 20-Mar-2025
# last edited: 10-Apr-2025
# by: dcaro, Tecnológico de Monterrey, BRAIN.

from socket import *
from struct import *
from RDA import *
import tensorflow as tf
from tensorflow.keras.models import load_model                       # type: ignore
import numpy as np
import pyautogui as pg
import subprocess
import json
import threading
import queue
import matplotlib.pyplot as plt
from scipy import signal
from win32api import GetSystemMetrics
from scipy.signal import savgol_filter, decimate
import time
import ctypes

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
# Load trained model
my_model = load_model('Models/Simplest4_01_May.keras')
# my_model.summary()

# General parameters
fs = 1000
window_size = 300
stride = 19
pg.FAILSAFE = False
pg.PAUSE = 0
lo = 0.1
hi = 40
width = GetSystemMetrics(0)
height = GetSystemMetrics(1)
full_predictions = np.zeros((window_size, 3))
b, a = signal.butter(4, [lo, hi], btype='band', fs=fs)

#_______________________________________________________________________________________________
# 1. Start the TCP/IP connection
con = socket(AF_INET, SOCK_STREAM)

# Do ipconfig in powershell and then use WSL vEthernet IP -dcaro
con.connect(("172.27.192.1", 51244))
# Connect to port 51234 for 16-bit data
# Connect to port 51244 for 32-bit data

# Loop parameters
finish = False
calibration_done = False
first_start = True
first_results = True
my_win = []
lastBlock = -1
EOG_channels = 4
test = range(1000)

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
        my_win2 = np.array(my_win)
        my_win2 = my_win2.reshape(-1, channelCount)
        my_win2 = my_win2[:,:4].T

        if not(calibration_done):
            if first_start:
                ET4_3_thread = threading.Thread(target=run_animation, daemon=True)
                print('Staring calibration...')
                ET4_3_thread.start()
                first_start = False

            if not ET4_3_queue.empty():
                calibration_done = True
                test_id = my_win2.shape[1]

        if calibration_done:
            if first_results:
                ET4_3_thread.join()
                h_true, v_true, double_blinks = ET4_3_queue.get()
                h_true, v_true, double_blinks = np.array(h_true), np.array(v_true), np.array(double_blinks)
                Y_train = np.stack((h_true, v_true, double_blinks), axis=1) 

                # Bandpass filter (0.1 - 40 Hz)
                my_win2 = signal.filtfilt(b, a, my_win2, axis=1)

                # Common Average Reference
                my_reference = my_win2.mean(axis=0)
                my_win2 = my_win2 - my_reference

                # Drop unnecessary samples
                end_id = (test_id) - 1050
                train_size = h_true.shape[0]
                X_train = my_win2[:, end_id - train_size:end_id]

                # Normalize
                my_maxs = np.max(np.absolute(X_train), axis=1)
                my_maxs = my_maxs[:, np.newaxis]
                X_train = X_train / my_maxs
 
                print(np.min(X_train[0, :]), np.max(X_train[0, :]), np.mean(X_train[0, :]))
                print(np.min(X_train[1, :]), np.max(X_train[0, :]), np.mean(X_train[1, :]))
                print(np.min(X_train[2, :]), np.max(X_train[0, :]), np.mean(X_train[2, :]))
                print(np.min(X_train[3, :]), np.max(X_train[0, :]), np.mean(X_train[3, :]))

                # Window data
                X_train = X_train.T
                start_indices = range(0, train_size - window_size + 1, stride)
                Y_train_wins = np.array([Y_train[i:i+window_size, :] for i in start_indices])
                X_train_wins = np.array([X_train[i:i+window_size, :] for i in start_indices])

                print('Model ready to predict :)')
                subprocess.Popen(['python', 'dcaro_Overlay.py'])
                print('Cursor overlay active now...')
                
                first_results = False
        
        
        if my_win2.shape[1] > window_size and not(first_results):    
            # Drop unnecessary samples
            my_win2 = my_win2[:, -window_size:]

            # Bandpass filter (0.1 - 40 Hz)
            my_win2 = signal.filtfilt(b, a, my_win2, axis=1)

            # Common Average Reference
            my_win2 = my_win2 - my_reference[-window_size:]

            # Normalize to calibration maxs
            my_win2 = my_win2 / my_maxs
            # my_win2 is in the range[-1 1] with a mean of 0

            my_x = (my_win2[0, :] - my_win2[1, :]) 
            my_y = (my_win2[2, :] - my_win2[3, :]) 
            # Both my_x & my_y are in the range [-1 , 1] with a mean of 0      

            my_x = (my_x + 1) / 2
            my_y = (my_y + 1) / 2
            # Both my_x & my_y are in the range [0, 1] with a mean of 0.5}
            # print(np.mean(my_x), np.mean(my_y))

            my_x_coord = (width - (width * my_x)).astype(int)
            my_y_coord = (height - (height * my_y)).astype(int)
            my_x_coord = savgol_filter(my_x_coord, window_size, 2, axis=0)
            my_y_coord = savgol_filter(my_y_coord, window_size, 2, axis=0)

            start = time.time()
            clicked = False
            for i in range(my_x_coord.shape[0]):
                dcaro_moveTo(round(my_x_coord[i]), round(my_y_coord[i]))
            # pg.moveTo(np.mean(my_x_coord), np.mean(my_y_coord), duration=0.02)
            end = time.time()
            print(f"Execution time: {end - start:.4f}")
            # for i in range(window_size):
                # pg.moveTo(my_x_coord[i], my_y_coord[i], duration=0)
                # pg.moveTo(test[i], test[i], duration=0)
                # if my_blinks[i] == 1 and not clicked:
                    # pg.click()
                    # print('Click')
                    # clicked = True

            my_win = []
            my_win2 = []
        """
        # Bandpass filter
        if my_win2.shape[1] > 4000 and not(first_results):
            my_win2 = my_win2[:, -4000:]
            fig, axs = plt.subplots(4, 1, sharex=True)
            axs[0].plot(my_win2[0, :], color='blue')
            axs[1].plot(my_win2[1, :], color='blue')
            axs[2].plot(my_win2[2, :], color='blue')
            axs[3].plot(my_win2[3, :], color='blue')
            plt.show()
            input()

            my_win2 = signal.filtfilt(b, a, my_win2, axis=1)
            fig, axs = plt.subplots(4, 1, sharex=True)
            axs[0].plot(my_win2[0, :], color='blue')
            axs[1].plot(my_win2[1, :], color='blue')
            axs[2].plot(my_win2[2, :], color='blue')
            axs[3].plot(my_win2[3, :], color='blue')
            plt.show()
            input()

            # Common Average Reference
            # my_win2 = my_win2 - my_reference[-my_win2.shape[1]:]
            # fig, axs = plt.subplots(4, 1, sharex=True)
            # axs[0].plot(my_win2[0, :], color='blue')
            # axs[1].plot(my_win2[1, :], color='blue')
            # axs[2].plot(my_win2[2, :], color='blue')
            # axs[3].plot(my_win2[3, :], color='blue')
            # plt.show()
            # input()

            # Normalize to max
            # my_win2 = my_win2 / my_maxs

            my_win2 = my_win2 / 5000
            my_x = (my_win2[0, :] - my_win2[1, :])
            my_y = (my_win2[2, :] - my_win2[3, :])
            print(f"{np.mean(my_x):.4f}", "  ", f"{np.mean(my_y):.4f}")
            fig, axs = plt.subplots(2, 1, sharex=True)
            axs[0].plot(my_x, color='blue')
            axs[1].plot(my_y, color='blue')
            plt.show()
            input()

            my_x = savgol_filter(my_x, 800, 3)
            my_y = savgol_filter(my_y, 800, 3)
            fig, axs = plt.subplots(2, 1, sharex=True)
            axs[0].plot(my_x, color='blue')
            axs[1].plot(my_y, color='blue')
            plt.show()
            input()

            my_x_coord = width - (((my_x + 1) / 2) * width).astype(int)
            my_y_coord = height - (((my_y + 1) / 2) * height).astype(int)

            for i in range(4000):
                pg.moveTo(my_x_coord[i], my_y_coord[i], duration=0)

            my_win = []
            my_win2 = []
        """
    elif msgtype == 3:
        print("Stop")
        finish = True

con.close()