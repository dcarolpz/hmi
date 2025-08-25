# This is me trying to connect the LiveAmp with a PC. 
# started: 20-Mar-2025
# last edited: 10-Apr-2025
# by: dcaro, TecnolÃ³gico de Monterrey, BRAIN.

from socket import *
from struct import *
from RDA import *
import tensorflow as tf
from tensorflow.keras.models import load_model                       # type: ignore
import numpy as np
import time
import pyautogui as pg
import subprocess
import json
import threading
import queue
import matplotlib.pyplot as plt
from scipy import signal
from win32api import GetSystemMetrics
from scipy.signal import savgol_filter, decimate
tf.keras.config.enable_unsafe_deserialization()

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
my_model.summary()

# General parameters
fs1 = 1000
fs2 = 250
q = fs1 // fs2
window_size1 = 300
window_size2 = 75
stride = 19
pg.FAILSAFE = False
pg.PAUSE = 1/(2 * fs2)
lo = 0.1
hi = 40
width = GetSystemMetrics(0)
height = GetSystemMetrics(1)
full_predictions = np.zeros((window_size2, 3))
b, a = signal.butter(4, [lo, hi], btype='band', fs=fs2)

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
        # my_eeg = my_win2[:,4:8].T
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

                # Downsample the data to 250 Hz
                h_true, v_true, double_blinks = h_true[::q], v_true[::q], double_blinks[::q]
                my_win2 = decimate(my_win2, q, axis=1).T

                # Common Average Reference
                my_reference = my_win2.mean(axis=1)
                my_reference = my_reference.reshape(-1, 1)
                my_win2 = my_win2 - my_reference

                # Bandpass filter (0.1 - 40 Hz)
                my_win2 = signal.filtfilt(b, a, my_win2, axis=0)

                # Window data to fit model 
                train_size = h_true.shape[0]
                Y_train = np.stack((h_true, v_true, double_blinks), axis=1) 
                print(Y_train.shape)
                
                # Normalize to the 99.99 percentile of the data (including blinks)
                end_id = (test_id // q) - 260
                X_train = my_win2[end_id - train_size:end_id, :]

                my_maxs = np.max(np.absolute(X_train), axis=0)
                X_train = X_train / my_maxs

                # norm_factors = np.percentile(np.absolute(X_train), 99.99, axis=0)
                # for i in range(X_train.shape[1]):
                #     X_train[:, i] = X_train[:, i] / norm_factors[i]
                print(X_train.shape)

                fig, axs = plt.subplots(7, 1, sharex=True)
                axs[4].plot(h_true, color='lime')
                axs[4].set_title('X coordinate')

                axs[5].plot(v_true, color='cyan')
                axs[5].set_title('Y coordinate')

                axs[6].plot(double_blinks, color='red')
                axs[6].set_title('Double Blinks')

                axs[0].plot(X_train[:, 0], color='blue')
                axs[0].set_title('EOG Right')
                axs[1].plot(X_train[:, 1], color='orange')
                axs[1].set_title('EOG Left')
                axs[2].plot(X_train[:, 2], color='gold')
                axs[2].set_title('EOG Top')
                axs[3].plot(X_train[:, 3], color='purple')
                axs[3].set_title('EOG Bottom')
                plt.style.use('default')
                plt.xlabel('Sample number (250 Hz)')
                plt.tight_layout()
                plt.show()
                input()

                my_x = X_train[:, 0] - X_train[:, 1]
                my_y = X_train[:, 2] - X_train[:, 3]
                fig, axes = plt.subplots(2, 1, sharex=True)
                axes[0].plot(my_x, color='blue')
                axes[1].plot(my_y, color='blue')
                plt.show()
                input()

                start_indices = range(0, train_size - window_size2 + 1, stride)
                Y_train_wins = np.array([Y_train[i:i+window_size2, :] for i in start_indices])
                X_train_wins = np.array([X_train[i:i+window_size2, :] for i in start_indices])

                # Tune the model for current setup before predicting
                print('Tuning pre-trained model to current setup...')
                # my_model.fit(
                #     X_train_wins,
                #     [Y_train_wins[:, :, 0], Y_train_wins[:, :, 1], Y_train_wins[:, :, 2]],
                #     epochs=50,
                #     batch_size=32,
                #     shuffle=False,
                #     verbose=1
                #     # To hide training process, yes, verbose=0
                # )

                print('Model ready to predict :)')
                subprocess.Popen(['python', 'dcaro_Overlay.py'])
                print('Cursor overlay active now...')

                first_results = False

        if my_win2.shape[1] > window_size1 and not(first_results):    
            # Downsample the data to 250 Hz & drop unnecessary samples
            my_win2 = my_win2[:, -window_size1::q].T

            # Common Average Reference
            my_win2 = my_win2 - my_reference[-window_size2:, :]

            # Bandpass filter (0.1 - 40 Hz)
            my_win2 = signal.filtfilt(b, a, my_win2, axis=0)

            # Normalize to the 99.99 percentile of the data (including blinks)
            my_win2 = my_win2 / my_maxs

            my_x = my_win2[:, 0] - my_win2[:, 1]
            my_y = my_win2[:, 2] - my_win2[:, 3]
            # fig, axs = plt.subplots(2, 1, sharex=True)
            # axs[0].plot(x, color='blue')
            # axs[1].plot(y, color='blue')
            # plt.style.use('default')                
            # plt.show()
            # input()        

            # Predicting (pseudo) real-time
            my_win2 = my_win2.reshape(1, window_size2, 4)
            pred_x, pred_y, pred_blinks = my_model.predict(my_win2, verbose=0)
            predictions = np.concatenate([pred_x, pred_y, pred_blinks], axis=-1)
            predictions = np.squeeze(predictions, axis=0)

            # Add smoothing filter to predictions 
            predictions = savgol_filter(predictions, window_size2, 2, axis=0)
            for i in range(predictions.shape[0]):
                if predictions[i, 2] > 0.75:
                    predictions[i, 2] = 1
                else:
                    predictions[i, 2] = 0

            for i in range(predictions.shape[0]):
                if predictions[i, 2] == 1:
                    predictions[i, 1] = full_predictions[i-30, 1]
                    predictions[i, 0] = full_predictions[i-30, 0]
            predictions[:, :1] = savgol_filter(predictions[:, :1], window_size2, 2, axis=0)
            full_predictions = np.concatenate([full_predictions, predictions], axis=0)
            my_blinks = predictions[:, 2]

            # Scale predictions to screen size
            my_x_coord = (((my_x + 1) / 2) * width).astype(int)
            my_y_coord = (((my_y + 1) / 2) * height).astype(int)

            my_x_coord = savgol_filter(my_x_coord, window_size2, 2, axis=0)
            my_y_coord = savgol_filter(my_y_coord, window_size2, 2, axis=0)

            # Setting cursor position in predicted coords
            clicked = False
            for i in range(window_size2):
                # pg.moveTo(my_x_coord[i], my_y_coord[i], duration=0)
                if my_blinks[i] == 1 and not clicked:
                    # pg.click()
                    print('Click')
                    clicked = True
                    
            my_win = []
            my_win2 = []
            my_win3 = []
        
    elif msgtype == 3:
        print("Stop")
        finish = True   

con.close()