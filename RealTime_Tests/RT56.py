# Real Time Eye Tracker using a Kalman Filter
# started: 20-Mar-2025
# last edited: 11-May-2025
# by: dcaro, Tecnológico de Monterrey, BRAIN.

from socket import *
from struct import *
from RDA import *
import numpy as np
import subprocess
import json
import threading
import queue
import matplotlib.pyplot as plt
from scipy import signal
from win32api import GetSystemMetrics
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
# General parameters
fs = 250
window_size = 1000 # At original 1000 Hz
lo = 0.1
hi = 40
width = GetSystemMetrics(0)
height = GetSystemMetrics(1)
sos = signal.butter(4, [lo/500, hi/500], btype='band', output='sos')
sos2 = signal.butter(4, [lo/125, hi/125], btype='band', output='sos')
move_factor = 600
saved_x = width // 2
saved_y = height // 2
saved_h = 0
saved_v = 0
chunk = 35000

#_______________________________________________________________________________________________
# 1. Start the TCP/IP connection
con = socket(AF_INET, SOCK_STREAM)
con.connect(("172.27.192.1", 51244))

# Loop parameters
finish = False
calibration_done = False
first_start = True
first_results = True
my_win = []
my_data = []
lastBlock = -1

#_______________________________________________________________________________________________
# 2. Main Loop       |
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
        my_window = my_window[:, :4].T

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
                my_coords = Y_train[:, 0:2]

                # Bandpass filter (0.1 - 40 Hz)
                # my_window_cal = signal.sosfiltfilt(sos, my_window, axis=1)
                my_window = signal.detrend(my_window, type='constant', axis=1)
                my_window = signal.detrend(my_window, type='linear', axis=1)
                my_window = my_window[:, ::4]

                # Drop unnecessary samples
                end_id = (test_id - 1100) // 4
                train_size = h_true.shape[0]
                my_window = my_window[:, end_id - train_size: end_id]
                my_coords = Y_train[:, 0:2]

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

                # Create bidirectional channels
                horizontal = (my_window[1, :] - my_window[0, :]) 
                vertical = (my_window[3, :] - my_window[2, :])

                # Generate and hold tresholds to produce cursor movements
                h_tresh = 2 * np.std(horizontal)
                v_tresh = 1.75 * np.std(vertical)

                h_line = h_tresh * np.ones(horizontal.shape[0])
                v_line = v_tresh * np.ones(vertical.shape[0])
                
                fig, axes = plt.subplots(2, 1, sharex=True)
                axes[0].plot(horizontal, color='blue')
                axes[0].plot(h_line, linestyle='--', color='red')
                axes[0].plot(-h_line, linestyle='--', color='red')
                axes[0].set_title('Horizontal channel')

                axes[1].plot(vertical, color='blue')
                axes[1].plot(v_line, linestyle='--', color='red')
                axes[1].plot(-v_line, linestyle='--', color='red')
                axes[1].set_title('Vertical channel')
                plt.xlabel(f"Sample number ({fs} Hz)")
                plt.tight_layout()
                plt.show()
                input()

                print('Movement tresholds created :)')
                subprocess.Popen(['python', 'dcaro_Overlay.py'])
                # subprocess.Popen(['python', 'keyboard/Funcional4.py'])
                print('Cursor overlay active now.')
                first_results = False

                i = 0
                my_win = []
                my_window = []
                continue
         
        if my_window.shape[1] > window_size and not(first_results):
            i+=1
            start_time = time.time()

            # Bandpass filter (0.1 - 40 Hz)
            # my_window = signal.sosfiltfilt(sos, my_window, axis=1)
            my_window = signal.detrend(my_window, type='constant', axis=1)
            my_window = my_window[:, -window_size::4]

            # fig, axes = plt.subplots(4, 1, sharex=True)
            # axes[0].plot(my_window[0,:])
            # axes[1].plot(my_window[1,:])
            # axes[2].plot(my_window[2,:])
            # axes[3].plot(my_window[3,:])
            # plt.xlabel(f"Sample number ({fs} Hz)")
            # plt.tight_layout()
            # plt.show()
            # input()

            # Create bidirectional channels
            horizontal = my_window[1, :] - my_window[0, :]
            vertical = my_window[3, :] - my_window[2, :]
            horizontal = signal.detrend(horizontal, type='constant')
            vertical = signal.detrend(vertical, type='constant')

            if i == 1:
                initial_h = 0
                initial_v = 0
            else:
                initial_h = horizontal[0]
                initial_v = vertical[0]
                
            horizontal = (horizontal - initial_h) + saved_h
            vertical = (vertical - initial_v) + saved_v

            # Detect eye movements (pulses)         
            x_moves = np.where(horizontal > h_tresh, 1, np.where(horizontal < -h_tresh, -1, 0))
            y_moves = np.where(vertical > v_tresh, -1, np.where(vertical < -v_tresh, 1, 0))
            
            h_line = h_tresh * np.ones(horizontal.shape[0]) 
            v_line = v_tresh * np.ones(vertical.shape[0]) 

            fig, axes = plt.subplots(3, 1, sharex=True)
            axes[0].plot(horizontal, color='blue', alpha=0.5)
            axes[0].plot(h_line, linestyle='--', color='red')
            axes[0].plot(-h_line, linestyle='--', color='red')
            axes[0].set_title('Horizontal movements')

            axes[1].plot(vertical, color='blue', alpha=0.5)
            axes[1].plot(v_line, linestyle='--', color='red')
            axes[1].plot(-v_line, linestyle='--', color='red')
            axes[1].set_title('Vertical movements')

            axes[2].plot(x_moves, color='blue', alpha=0.5, label='Horizontal')
            axes[2].plot(y_moves, color='orange', alpha=0.5, label='Vertical')
            axes[2].set_title('Pulse detection')
            axes[2].legend()
            plt.xlabel(f"Sample number ({fs} Hz)")
            plt.tight_layout()
            plt.show()
            input()

            # Cursor position
            x_pos = np.cumsum(x_moves) / fs
            y_pos = np.cumsum(y_moves) / fs

            # Scale to screen size
            x_coord = move_factor * x_pos
            y_coord = move_factor * y_pos

            x_coord = x_coord + saved_x
            y_coord = y_coord + saved_y

            x_coord = np.clip(x_coord, 0, width)
            y_coord = np.clip(y_coord, 0, height)
            
            # Finally move the cursor
            for i in range(x_coord.shape[0]):
                dcaro_moveTo(round(x_coord[i]), round(y_coord[i]))
                time.sleep(0.0033) # 250 Hz

            saved_x = x_coord[-1]
            saved_y = y_coord[-1]
            saved_h = horizontal[-1]
            saved_v = vertical[-1]

            my_win = []
            my_window = []

            end_time = time.time()
            print(f"{round(saved_x)}, {round(saved_y)} -- {x_moves[-1]} {y_moves[-1]}")
            #print(f"Execution time: {end_time - start_time:.5} seconds.")

    elif msgtype == 3:
        print("Stop")
        finish = True

con.close()