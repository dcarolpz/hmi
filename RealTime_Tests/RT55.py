# Trying Dead Time Filter

# Real Time Eye Tracker using a Kalman Filter
# started: 20-Mar-2025
# last edited: 11-May-2025
# by: dcaro, Tecnológico de Monterrey, BRAIN.

from socket import *
from struct import *
from RDA import *
import numpy as np
import subprocess
import pyautogui as pg

import json
import threading
import queue
import matplotlib.pyplot as plt
from scipy import signal
from win32api import GetSystemMetrics
import time
import ctypes
from DT_pher import DeadTimeFilter
pg.FAILSAFE = False

dt_h = DeadTimeFilter(dead_time=1, fs=250)
dt_v = DeadTimeFilter(dead_time=1, fs=250)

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
move_factor = 500
saved_x = width // 2
saved_y = height // 2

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

def realtime_bandpass(win, sos, zi):
    """
    win : ndarray (4, window_size)
    sos  : sos matrix
    zi   : filter state, shape (n_sections, 2) or (n_ch, n_sections, 2)
    """
    # apply per‑channel, carrying state forward
    out = np.zeros_like(win)
    new_zi = np.zeros_like(zi)
    for ch in range(4):
        out[ch], new_zi[:, :] = signal.sosfilt(sos, win[ch], zi=zi)
    return out, new_zi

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
                train_size = h_true.shape[0]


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
                my_window = signal.sosfiltfilt(sos, my_window, axis=1)
                my_window = signal.detrend(my_window, axis=1, type = "constant")
                my_window = my_window[:, ::4]

                # Drop unnecessary samples
                end_id = (test_id - 1100) // 4
                train_size = h_true.shape[0]
                my_window = my_window[:, end_id - train_size: end_id]
                my_coords = Y_train[:, 0:2]

                # fig, axs = plt.subplots(7, 1, sharex=True)
                # axs[4].plot(h_true, color='lime')
                # axs[4].set_title('X coordinate')
                # axs[5].plot(v_true, color='cyan')
                # axs[5].set_title('Y coordinate')
                # axs[6].plot(double_blinks, color='red')
                # axs[6].set_title('Double Blinks')
                # axs[0].plot(my_window[0, :], color='blue')
                # axs[0].set_title('EOG Right')
                # axs[1].plot(my_window[1, :], color='orange')
                # axs[1].set_title('EOG Left')
                # axs[2].plot(my_window[2, :], color='gold')
                # axs[2].set_title('EOG Top')
                # axs[3].plot(my_window[3, :], color='purple')
                # axs[3].set_title('EOG Bottom')
                # plt.style.use('default')
                # plt.xlabel(f"Sample number ({fs} Hz)f")
                # plt.tight_layout()
                # plt.show()
                # input()

                # Create bidirectional channels
                horizontal = (my_window[1, :] - my_window[0, :]) 
                vertical = (my_window[3, :] - my_window[2, :])

                # Generate and hold tresholds to produce cursor movements
                h_tresh = 3 * np.std(horizontal)
                v_tresh = 1.5 * np.std(vertical)
                b_tresh = - 4 * np.std(vertical)

                h_line = h_tresh * np.ones(horizontal.shape[0])
                v_line = v_tresh * np.ones(vertical.shape[0])
                blink_line = b_tresh * np.ones(double_blinks.shape[0])
                
                fig, axes = plt.subplots(2, 1, sharex=True)
                axes[0].plot(horizontal, color='blue')
                axes[0].plot(h_line, linestyle='--', color='red')
                axes[0].plot(-h_line, linestyle='--', color='red')
                axes[0].set_title('Horizontal channel')

                axes[1].plot(vertical, color='blue')
                axes[1].plot(v_line, linestyle='--', color='red')
                axes[1].plot(-v_line, linestyle='--', color='red')
                axes[1].plot(blink_line, linestyle='--', color='green')
                axes[1].set_title('Vertical channel')
                plt.xlabel(f"Sample number ({fs} Hz)")
                plt.tight_layout()
                plt.show()
                input()

                h_state = 0
                v_state = 0
                h_saved_value = 0
                v_saved_value = 0
                batch_size = 50
                all_x_moves = np.empty((0,), dtype=int)
                all_y_moves = np.empty((0,), dtype=int)
                all_blinks = np.empty((0,), dtype=int)
                stuck = 750 # fs = 250

                print('Movement tresholds created :)')
                subprocess.Popen(['python', 'dcaro_Overlay.py'])
                subprocess.Popen(['python', 'keyboard/Funcional_Teclas5.py'])
                print('Cursor overlay active now.')
                first_results = False
         
        if my_window.shape[1] > window_size and not(first_results):
            start_time = time.time()

            # Drop unnecessary samples
            my_window = my_window[:, -window_size:]

            # fig, axes = plt.subplots(4, 1, sharex=True)
            # axes[0].plot(my_window[0,:])
            # axes[1].plot(my_window[1,:])
            # axes[2].plot(my_window[2,:])
            # axes[3].plot(my_window[3,:])
            # plt.xlabel(f"Sample number ({fs} Hz)")
            # plt.tight_layout()
            # plt.show()
            # input()

            # Bandpass filter (0.1 - 40 Hz)
            my_window = signal.sosfiltfilt(sos, my_window, axis=1)
            my_window = signal.detrend(my_window, type = "constant")
            my_window = my_window[:, ::4]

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

            # Detect eye movements (pulses)
            n_batches = my_window.shape[1] // batch_size
            x_moves = np.zeros(my_window.shape[1], dtype=int)
            y_moves = np.zeros(my_window.shape[1], dtype=int)
            blinks = np.zeros(my_window.shape[1], dtype=int)

            for b in range(n_batches):
                b_state = 0
                start = b * batch_size
                end = start + batch_size
                h_current_sample = horizontal[end - 1]
                v_current_sample = vertical[end - 1]

                if h_current_sample > h_saved_value + h_tresh:
                    h_state -= 1
                elif h_current_sample < h_saved_value - h_tresh:
                    h_state += 1

                if v_current_sample > v_saved_value + v_tresh:
                    v_state += 1
                elif v_current_sample < v_saved_value - v_tresh:
                    v_state -= 1

                if v_current_sample < v_saved_value - b_tresh:
                    b_state = 1
                
                h_state = np.clip(h_state, -1, 1)
                v_state = np.clip(v_state, -1, 1)

                x_moves[start:end] = h_state
                h_saved_value = h_current_sample
                y_moves[start:end] = v_state
                v_saved_value = v_current_sample
                blinks[start:end] = b_state

            # for i in range(x_moves.shape[0]):
                # x_moves[i] = dt_h.process(x_moves[i])
                # y_moves[i] = dt_v.process(y_moves[i])

            h_line = h_tresh * np.ones(horizontal.shape[0]) 
            v_line = v_tresh * np.ones(vertical.shape[0]) 
            b_line = b_tresh * np.ones(blinks.shape[0])

            # fig, axes = plt.subplots(3, 1, sharex=True)
            # axes[0].plot(horizontal, color='blue', alpha=0.5)
            # axes[0].plot(h_line, linestyle='--', color='red')
            # axes[0].plot(-h_line, linestyle='--', color='red')
            # axes[0].set_title('Horizontal movements')

            # axes[1].plot(vertical, color='blue', alpha=0.5)
            # axes[1].plot(v_line, linestyle='--', color='red')
            # axes[1].plot(-v_line, linestyle='--', color='red')
            # axes[1].set_title('Vertical movements')

            # axes[2].plot(x_moves, color='blue', alpha=0.5, label='Horizontal')
            # axes[2].plot(y_moves, color='orange', alpha=0.5, label='Vertical')
            # axes[2].set_title('Pulse detection')
            # axes[2].legend()
            # plt.xlabel(f"Sample number ({fs} Hz)")
            # plt.tight_layout()
            # plt.show()
            # input()
        
            all_x_moves = np.concatenate([all_x_moves, x_moves])
            all_y_moves = np.concatenate([all_y_moves, y_moves])
            all_blinks = np.concatenate([all_blinks, blinks])

            if all_x_moves.shape[0] > stuck and np.mean(all_x_moves[-stuck:]) != 0:
                h_state = 0
            if all_y_moves.shape[0] > stuck and np.mean(all_y_moves[-stuck:]) != 0:
                v_state = 0

            # for i in range(0, x_moves.shape[0], batch_size):
            #     if x_moves[i] == 1:
            #         h = 'Left'
            #     elif x_moves[i] == -1:
            #         h = 'Right'
            #     else: 
            #         h = 'None'

            # for i in range(0, y_moves.shape[0], batch_size):
            #     if y_moves[i] == 1:
            #         v = 'Left'
            #     elif y_moves[i] == -1:
            #         v = 'Right'
            #     else: 
            #         v = 'None'

            # print(h, v)

            for i in range(0, x_moves.shape[0], 2 * batch_size):
                if x_moves[i] != 0:
                # si h_state == -1 ← izquierda, si == 1 → derecha
                    pg.press('left' if x_moves[i] < 0 else 'right')
                if y_moves[i] != 0:
                # si v_state == -1 ← arriba, si == 1 → abajo
                    pg.press('up' if y_moves[i] < 0 else 'down')

                if blinks[i] == 1:
                    pg.press('enter')
                    print("Blink")


                # Resetea estados para la siguiente ventana
                # h_state = 0
                # v_state = 0

            # # Cursor position
            # x_pos = np.cumsum(x_moves) / fs
            # y_pos = np.cumsum(y_moves) / fs

            # # Scale to screen size
            # x_coord = move_factor * x_pos
            # y_coord = move_factor * y_pos

            # x_coord = x_coord + saved_x
            # y_coord = y_coord + saved_y

            # x_coord = np.clip(x_coord, 0, width)
            # y_coord = np.clip(y_coord, 0, height)
            
            # # Finally move the cursor
            # for i in range(x_coord.shape[0]):
            #     dcaro_moveTo(round(x_coord[i]), round(y_coord[i]))
            #     time.sleep(0.0033) # 250 Hz

            # saved_x = x_coord[-1]
            # saved_y = y_coord[-1]
            my_win = []
            my_window = []

            end_time = time.time()
            print(f"{round(saved_x)}, {round(saved_y)} -- {h_state} {v_state}")
            # print(f"Execution time: {end_time - start_time:.5} seconds.")

    elif msgtype == 3:
        print("Stop")
        finish = True

con.close()