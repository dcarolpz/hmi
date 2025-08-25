import matplotlib.pyplot as plt
import matplotlib as mpl
import time
from matplotlib.patches import Circle
import numpy as np
import json

class dcaro_calibration:
    def dcaro_cla():
        fig = plt.gcf()
        plt.cla()
        ax = fig.gca()
        ax.set_xlim(-2, 2)
        ax.set_ylim(-1.25, 1.25)
        plt.axis('off')

    def dcaro_countdown():
        start = time.time()

        plt.ion()
        mpl.rcParams['toolbar'] = 'None'
        plt.style.use('dark_background')
        fig, ax = plt.subplots(layout="constrained")
        figManager = plt.get_current_fig_manager()
        figManager.full_screen_toggle()
        dcaro_calibration.dcaro_cla()

        ax.text(-0.015, -0.015, '3', color='w', size=24)
        plt.pause(1)
        plt.draw()
        
        dcaro_calibration.dcaro_cla()
        ax.text(-0.015, -0.015, '2', color='w', size=24)
        plt.pause(1)
        plt.draw()

        dcaro_calibration.dcaro_cla()
        ax.text(-0.015, -0.015, '1', color='w', size=24)
        plt.pause(1)
        plt.draw()

        end = time.time()
        return end-start

    def dcaro_circle(target_pos, target_pause, target_color='k'):
        dcaro_calibration.dcaro_cla()
        my_circle = Circle(target_pos, 0.05, color=target_color)
        fig = plt.gcf()
        ax = fig.gca()
        ax.add_patch(my_circle)
        plt.pause(target_pause)
        plt.draw()    

    def dcaro_end():
        dcaro_calibration.dcaro_cla()
        fig = plt.gcf()
        ax = fig.gca()
        ax.text(-0.015, -0.015, 'End', color='w', size=24)
        plt.pause(1)
        plt.draw()
        plt.close()

    def eye_tracker4_3():
        n = 8                       # Will never change.
        tar_pause = 1               # Pause for each target(s).
        interval = [2.5, 4]         # Interval for pauses at the origin.
        min_rest_pause = 1          # Min pause between two blink targets.
        ending_time = 1.5           # Time before "End" text appears.

        og_pauses = interval[0] + (np.ptp(interval)) * np.random.rand(10, 1)

        angles = np.deg2rad(np.arange(0, 8)*int(360/8))
        seq = np.ones(len(angles))
        seq[1::2] = np.sqrt(2)

        n_blinks = n // 2
        blinks = np.random.permutation(2 * n)
        blinks = blinks[:n_blinks]
        blink_id = 0

        tar_x = np.multiply(seq, np.cos(angles))
        tar_y = np.multiply(seq, np.sin(angles))
        order = np.random.permutation(n)

        tar_x = tar_x[order]
        tar_y = tar_y[order]

        my_times = []
        dcaro_calibration.dcaro_countdown()
        start_time = time.time()
        for i in range(n):
            if blink_id in blinks:
                dcaro_calibration.dcaro_circle((0, 0), min_rest_pause, 'r')
                dcaro_calibration.dcaro_circle((0, 0), tar_pause, 'b')
                dcaro_calibration.dcaro_circle((0, 0), og_pauses[i]-tar_pause-min_rest_pause, 'r')
            else:
                dcaro_calibration.dcaro_circle((0, 0), og_pauses[i], 'r')
            
            blink_id+=1
            dcaro_calibration.dcaro_circle((0, 0), target_pause=0.001)
            my_times.append(time.time() - start_time)     

            if blink_id in blinks:
                dcaro_calibration.dcaro_circle((tar_x[i], tar_y[i]), tar_pause, 'r')
            else:
                dcaro_calibration.dcaro_circle((tar_x[i], tar_y[i]), tar_pause, 'r')
            dcaro_calibration.dcaro_circle((tar_x[i], tar_y[i]), target_pause=0.001)
            blink_id+=1

        dcaro_calibration.dcaro_circle((0, 0), ending_time, 'r')
        dcaro_calibration.dcaro_circle((0, 0), target_pause=0.001)
        dcaro_calibration.dcaro_end()

        fs = 1000
        my_times.append(my_times[-1] + ending_time + tar_pause)
        my_times = [round(my_time, 3) for my_time in my_times]
        moving_id = [np.arange(int(fs * my_times[i]), int(fs * (my_times[i] + tar_pause))) for i in range(8)]

        length = int(fs*my_times[-1])
        h_true = np.zeros(length)
        v_true = np.zeros(length)
        double_blinks = np.zeros(length)

        for i in range(n):
            indices = moving_id[i]
            h_true[indices] = tar_x[i]
            v_true[indices] = tar_y[i]

        blinking_id = []
        real_blinks = np.array([(blink + 1)/2 for blink in blinks])
        for i in range(n_blinks):
            rb = real_blinks[i]
            if rb % 1 != 0:
                idx = int(np.ceil(rb).item()) - 1
                
                start = int(fs*(my_times[idx] + min_rest_pause - og_pauses[idx].item()))
                end = int(fs*(my_times[idx] + min_rest_pause - og_pauses[idx].item() + tar_pause))
            else:
                idx = int(rb) - 1
                start = int(fs*my_times[idx]) 
                end = int(fs*(my_times[idx] + tar_pause))
            blinking_id.append(np.arange(start + 300, end - 300 + 1))
        length = int(fs*my_times[-1])
        double_blinks = np.zeros(length)

        for indices in blinking_id:
            indices = indices[indices < length]
            double_blinks[indices] = 1

        # Uncomment to see dcaro_stacked but here
        """
        fig, axs = plt.subplots(3, 1, sharex=True)
        axs[0].plot(h_true, color='blue')
        axs[0].set_title('Horizontal (h_true)')

        axs[1].plot(v_true, color='green')
        axs[1].set_title('Vertical (v_true)')

        axs[2].plot(double_blinks, color='red')
        axs[2].set_title('Double Blinks')

        plt.style.use('default')
        plt.xlabel('Sample')
        plt.tight_layout()
        plt.show()
        input()
        """
        return (h_true, v_true, double_blinks)

if __name__ == '__main__':
    h_true, v_true, double_blinks = dcaro_calibration.eye_tracker4_3()
    output = {
        "h_true": h_true.tolist(),
        "v_true": v_true.tolist(),
        "double_blinks": double_blinks.tolist()
    }
    print(json.dumps(output))
