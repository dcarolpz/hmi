# Real Time Eye Tracker using a Kalman Filter
# started: 20-Mar-2025
# last edited: 11-May-2025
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
from dcaro_KF import KF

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
window_size = 4000 # At original 1000 Hz
pg.FAILSAFE = False
pg.PAUSE = 0
lo = 0.1
hi = 40
width = GetSystemMetrics(0)
height = GetSystemMetrics(1)
print(width, height)
b, a = signal.butter(4, [lo, hi], btype='band', fs=fs)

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

                # Downsample everything
                h_true = h_true[::4]
                v_true = v_true[::4]
                double_blinks = double_blinks[::4]
                Y_train = np.stack((h_true, v_true, double_blinks), axis=1) 

                # Bandpass filter (0.1 - 40 Hz)
                my_window = my_window[:, ::4]
                my_window = signal.filtfilt(b, a, my_window, axis=1)

                # Drop unnecessary samples
                end_id = (test_id - 1100) // 4
                train_size = h_true.shape[0]
                my_window = my_window[:, end_id - train_size: end_id]
                my_coords = Y_train[:, 0:2]

                # Hold baseline, mu & sigma to remove drift in real-time
                baseline = np.mean(my_window[:, my_window.shape[1] - window_size:my_window.shape[1]], axis=1)
                mu = np.mean(my_window, axis=1)
                sigma = np.std(my_window, axis=1)

                # Standardizing
                my_window = (my_window - mu[:, np.newaxis]) / sigma[:, np.newaxis]

                fig, axs = plt.subplots(7, 1, sharex=True)
                axs[4].plot(h_true, color='lime')
                axs[4].set_title('X coordinate')
                axs[5].plot(v_true, color='cyan')
                axs[5].set_title('Y coordinate')
                axs[6].plot(double_blinks, color='red')
                axs[6].set_title('Double Blinks')
                axs[0].plot(my_window[0, :], color='blue')
                axs[0].set_title('EOG Right')
                axs[1].plot(my_window[1, :], color='orange')
                axs[1].set_title('EOG Left')
                axs[2].plot(my_window[2, :], color='gold')
                axs[2].set_title('EOG Top')
                axs[3].plot(my_window[3, :], color='purple')
                axs[3].set_title('EOG Bottom')
                plt.style.use('default')
                plt.xlabel(f"Sample number ({fs} Hz)f")
                plt.tight_layout()
                plt.show()
                input()

                H, R = KF.dcaro_gets_HR(my_window, my_coords)
                my_kf = KF(initial_pos_h = 0.0,
                           initial_vel_h = 0.0,
                           initial_pos_v = 0.0,
                           initial_vel_v = 0.0, 
                           accel_variance = 256,
                           H = 1.5 * H,
                           R = R)

                print('Kalman filter ready :)')
                subprocess.Popen(['python', 'dcaro_Overlay.py'])
                print('Cursor overlay active now...')
                first_results = False

                np.savez(
                    'calibration_data2.npz',
                    my_window=my_window,
                    my_coords=my_coords
                )
         
        if my_window.shape[1] > window_size and not(first_results):
            start = time.time()
            # Drop unnecessary samples
            my_window = my_window[:, -window_size::4]
            my_window = my_window - baseline[:, np.newaxis]

            # Bandpass filter (0.1 - 40 Hz)
            my_window = signal.filtfilt(b, a, my_window, axis=1)

            # Standardizing
            my_window = (my_window - mu[:, np.newaxis]) / sigma[:, np.newaxis]

            # Predict and update with Kalman Filter
            my_x = []
            my_y = []
            for i in range(window_size // 4):
                z = my_window[:, i]
                my_kf.predict(1/fs)
                my_kf.update(z)

                pH, pV = my_kf.gaze
                my_x.append(pH)
                my_y.append(pV)

            my_x = np.array(my_x)
            my_y = np.array(my_y)
            # Scale filtered EOG to screen size
            my_x_scaled = ((0.5 * my_x) + 1) / 2
            my_y_scaled = (my_y + 1) / 2
            x_coords = (width - (my_x_scaled * width)).astype(int)
            y_coords = (height - (0.9 * my_y_scaled * height)).astype(int)

            fig, axes = plt.subplots(2, 1, sharex=True)
            axes[0].plot(my_window[0, :] - my_window[1, :], color='blue')
            axes[0].plot(my_x, color='red', alpha = 0.8)
            axes[1].plot(my_window[2, :] - my_window[3, :], color='blue')
            axes[1].plot(my_y, color='red', alpha=0.8)
            plt.xlabel(f"Sample number ({fs} Hz)")
            plt.tight_layout()
            plt.show()
            input()

            # Set cursor position
            for i in range(window_size // 4):
                dcaro_moveTo(round(x_coords[i]), round(y_coords[i]))
                time.sleep(0.003)

            my_win = []
            my_window = []

            end = time.time()
            print(f"Execution time: {end - start:.4} seconds.")

    elif msgtype == 3:
        print("Stop")
        finish = True

con.close()