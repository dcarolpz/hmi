# HMI
# started: 20-Mar-2025
# last edited: 26-May-2025
# by: dcaro, pherrera; Tecnológico de Monterrey, BRAIN.

from socket import *
from struct import *
from RDA import *
import numpy as np
import pyautogui as pg
import subprocess, json, threading, queue, time
from scipy import signal
from win32api import GetSystemMetrics
import ctypes
import matplotlib.pyplot as plt

#------------------------------------------------------------------------------
# Utils: Moving average filter
#------------------------------------------------------------------------------
def movMean(x, N):
    return np.convolve(x, np.ones((N,))/N)[(N-1):]

#------------------------------------------------------------------------------
# Utils: move cursor via Win32 API
#------------------------------------------------------------------------------
user32 = ctypes.windll.user32

def set_cursor(x, y):
    user32.SetCursorPos(x, y)

#------------------------------------------------------------------------------
# Calibration stub (unchanged)
#------------------------------------------------------------------------------
ET4_3_queue = queue.Queue()

def ET4_3():
    res = subprocess.run(['python', 'dcaro_calibration3.py'],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if res.returncode == 0:
        d = json.loads(res.stdout)
        return np.array(d['h_true']), np.array(d['v_true']), np.array(d['double_blinks'])
    else:
        raise RuntimeError(res.stderr)

def start_calibration():
    t = threading.Thread(target=lambda q: q.put(ET4_3()), args=(ET4_3_queue,), daemon=True)
    t.start()
    return t

#------------------------------------------------------------------------------
# Parameters
#------------------------------------------------------------------------------
fs = 250                    # OG sampling rate
nyq = fs / 2                 # Nyquist
lo, hi = 0.5, 20             # bandpass 0.5-20 Hz
sos1 = signal.butter(4, [lo/nyq, hi/nyq], btype='band', output='sos')
sos2 = signal.butter(4, hi/nyq, btype='low', output='sos')

dead_time = 0.2              # seconds, ignore events within
window_std_len = fs          # 1 s buffer for adaptive threshold
alpha = 0.99                 # EMA coeff for baseline

# Screen dims
width  = GetSystemMetrics(0)
height = GetSystemMetrics(1)
move_factor = 400
saved_x = width // 2
saved_y = height // 2

#------------------------------------------------------------------------------
# Real-time filter state initialization
#------------------------------------------------------------------------------
dt_min = fs*0.25            # fs = 250 Hz
th = 2
baseline_h = 0.0
baseline_v = 0.0
std_buffer_h = []
std_buffer_v = []
last_event_h = 0
last_event_v = 0
window_size = 250
my_data = []

#------------------------------------------------------------------------------
# TCP/IP setup
#------------------------------------------------------------------------------
con = socket(AF_INET, SOCK_STREAM)
con.connect(('172.27.192.1', 51244))
finish = False
cal_done = False
cal_thread = None
first = True

#------------------------------------------------------------------------------
# Main loop
#------------------------------------------------------------------------------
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

        my_data.extend(data) 
        arr = np.array(my_data)
        arr = arr.reshape(-1, channelCount)
        arr = arr[:, :4].T
        arr = arr[:, ::4]

        # Calibration
        if not cal_done:
            if cal_thread is None:
                cal_thread = start_calibration()
            if not ET4_3_queue.empty():
                h_true, v_true, double_blinks = ET4_3_queue.get()
                h_true, v_true, double_blinks = np.array(h_true), np.array(v_true), np.array(double_blinks)
                h_true = h_true[::4]
                v_true = v_true[::4]
                double_blinks = double_blinks[::4]
                my_coords = np.stack((h_true, v_true, double_blinks)).T

                cal_done = True
                test_id = arr.shape[1]
            continue

        if cal_done and first: 
            end_id = test_id - (1100 // 4)
            train_size = h_true.shape[0]
            arr = arr[:, end_id - train_size:end_id]

            # np.savez(
            #         'Cal_581.npz',
            #         my_window=arr,
            #         my_coords=my_coords
            #     )
            
            # fig, axs = plt.subplots(7, 1, sharex=True)
            # axs[4].plot(h_true, color='lime')
            # axs[4].set_title('X coordinate')
            # axs[5].plot(v_true, color='cyan')
            # axs[5].set_title('Y coordinate')
            # axs[6].plot(double_blinks, color='red')
            # axs[6].set_title('Double Blinks')
            # axs[0].plot(arr[0, :], color='blue')
            # axs[0].set_title('EOG Right')
            # axs[1].plot(arr[1, :], color='orange')
            # axs[1].set_title('EOG Left')
            # axs[2].plot(arr[2, :], color='gold')
            # axs[2].set_title('EOG Top')
            # axs[3].plot(arr[3, :], color='purple')
            # axs[3].set_title('EOG Bottom')
            # plt.style.use('default')
            # plt.xlabel(f"Sample number ({fs} Hz)f")
            # plt.tight_layout()
            # plt.show()
            # input()

            arr = signal.sosfiltfilt(sos1, arr, axis=1)
            #arr = arr[:, ::4]

            # horizontal = arr[:, 0] - arr[:, 1]
            # vertical = arr[:, 2] - arr[:, 3]

            right = arr[0, :]
            left = arr[1, :]
            up = arr[2, :]
            down = arr[3, :]

            right = movMean(right, 25)
            left = movMean(left, 25)
            up = movMean(up, 25)
            down = movMean(down, 25)
            
            right_diff = np.gradient(right)
            left_diff = np.gradient(left)
            up_diff = np.gradient(up)
            down_diff = np.gradient(down)
            
            right_diff = signal.detrend(right_diff, type = 'constant')
            left_diff = signal.detrend(left_diff, type = 'constant')
            up_diff = signal.detrend(up_diff, type = 'constant')
            down_diff = signal.detrend(down_diff, type = 'constant')

            horizontal_diff = right_diff - left_diff
            vertical_diff = up_diff - down_diff

            # horizontal = movMean(horizontal, 25)
            # vttical = movMean(vertical, 25)

            # horizontal_diff = np.gradient(horizontal)
            # vertical_diff = np.gradient(vertical)

            # horizontal_diff = signal.detrend(horizontal_diff, type='constant')
            # vertical_diff = signal.detrend(vertical_diff, type='constant')
            
            h_tresh = th * np.std(horizontal_diff)
            h_line = h_tresh * np.ones(horizontal_diff.shape[0])
            v_tresh = th * np.std(vertical_diff)
            v_line = v_tresh * np.ones(vertical_diff.shape[0])
            my_data = []
            arr = []
            
            first = False
            fig, axes = plt.subplots(4, 1, sharex=True)
            axes[0].plot(h_true)
            axes[1].plot(v_true)

            axes[2].plot(vertical_diff, color='blue')
            axes[2].plot(v_line, linestyle='--', color='red')
            axes[2].plot(-v_line, linestyle='--', color='red')
            axes[2].set_title('vertical diff')

            axes[3].plot(horizontal_diff, color='blue')
            axes[3].plot(h_line, linestyle='--', color='red')
            axes[3].plot(-h_line, linestyle='--', color='red')
            axes[3].set_title('horizontal diff')
            plt.style.use('default')
            plt.xlabel(f"Sample number ({fs} Hz)")
            plt.tight_layout()
            plt.show()
            input()

            subprocess.Popen(['python', 'keyboard/Funcional_Teclas8.py'])
            continue

        if arr.shape[1] > window_size and not(first):
            # Pre-process block (sosfiltfilt no phase distortion)
            arr = arr[:, -window_size:]
            arr = signal.sosfiltfilt(sos2, arr, axis=1)
            arr = signal.detrend(arr, type='linear', axis=1)
            
            # horizontal = arr[:, 0] - arr[:, 1]
            # vertical = arr[:, 2] - arr[:, 3]

            # horizontal = movMean(horizontal, 25)
            # vttical = movMean(vertical, 25)

            # horizontal_diff = np.gradient(horizontal)
            # vertical_diff = np.gradient(vertical)

            right = arr[0, :]
            left = arr[1, :]
            up = arr[2, :]
            down = arr[3, :]

            right = movMean(right, 25)
            left = movMean(left, 25)
            up = movMean(up, 25)
            down = movMean(down, 25)
            
            right_diff = np.gradient(right)
            left_diff = np.gradient(left)
            up_diff = np.gradient(up)
            down_diff = np.gradient(down)
            
            right_diff = signal.detrend(right_diff, type = 'constant')
            left_diff = signal.detrend(left_diff, type = 'constant')
            up_diff = signal.detrend(up_diff, type = 'constant')
            down_diff = signal.detrend(down_diff, type = 'constant')

            horizontal_diff = right_diff - left_diff
            vertical_diff = up_diff - down_diff

            v_max = np.max(vertical_diff)
            v_i_max = np.argmax(vertical_diff)    
            v_min = np.min(vertical_diff)
            v_i_min = np.argmin(vertical_diff)

            dt_v = v_i_max - v_i_min

            h_max = np.max(horizontal_diff)
            h_i_max = np.argmax(horizontal_diff)    
            h_min = np.min(horizontal_diff)
            h_i_min = np.argmin(horizontal_diff)

            dt_h = h_i_max - h_i_min
            print(dt_v, dt_h)
            print("Horizontal: ",h_max, h_min, "Th: ", h_tresh)
            print("Vertical: ",v_max, v_min, "Th: ", v_tresh)

            if h_max > h_tresh and h_min < -h_tresh and h_i_max < h_i_min:
                if np.abs(dt_h) > dt_min:
                    print("Right")
                    pg.press('right')
                    my_data = []
                    arr = []
                    continue

            elif h_max > h_tresh and h_min < -h_tresh and h_i_min < h_i_max:
                if np.abs(dt_h) > dt_min:
                    print("Left")
                    pg.press('left')
                    my_data = []
                    arr = []
                    continue

            elif v_max > v_tresh and v_min < -v_tresh and v_i_max < v_i_min:
                if np.abs(dt_v) > dt_min:
                    print("Up")
                    pg.press('up')
                    my_data = []
                    arr = []
                    continue

            elif v_max > v_tresh and v_min < -v_tresh and v_i_min < v_i_max:
                if np.abs(dt_v) > dt_min:
                    print("Down")
                    pg.press('down')
                    my_data = []
                    arr = []
                    continue

            my_data = []
            arr = []

    elif msgtype == 3:
        finish = True

con.close()