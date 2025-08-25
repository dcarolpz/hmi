# Dead Time Filter 
# by: Pablo Herrera & dcaro
# 19-May-2025

class DeadTimeFilter:
    def __init__(self, dead_time:float, fs:int):
        self.dead_samples = int(dead_time * fs)
        self.last_dir     = 0
        self.counter      = self.dead_samples

    def process(self, x):
        # Determine direction (-1, 0, +1)
        d = 1 if x > 0 else (-1 if x < 0 else 0)
        self.counter += 1
        # Reject inverse within dead time
        if d == -self.last_dir and self.counter < self.dead_samples:
            return 0
        if d != 0:
            self.last_dir = d
            self.counter  = 0
        return d
    
class DeadTimeFilter2:
    def __init__(self, fs:int):
        self.fs = fs
        self.last_dir = 0

    def process(self, x, dead_samples:int):
        # Determine direction (-1, 0, +1)
        d = 1 if x > 0 else (-1 if x < 0 else 0)
        self.counter += 1
        # Reject inverse within dead time
        if d == -self.last_dir and self.counter < self.dead_samples:
            return 0
        if d != 0:
            self.last_dir = d
            self.counter  = 0
        return d