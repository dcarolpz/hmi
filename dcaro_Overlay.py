# dcaro_Overlay.py
# This script creates a transparent circle overlay that follows the cursor.
# It is called as a subprocess from the main script. 
# started: 09-Apr-2025
# last edited: 09-Apr-2025
# by: dcaro, Tecnológico de Monterrey, BRAIN.  

import sys
from PyQt5 import QtWidgets, QtCore, QtGui

class dcaro_Overlay(QtWidgets.QWidget):
    def __init__(self, circle_size=30, update_interval=5):
        super().__init__()
        self.circle_size = circle_size

        self.setWindowFlags(
            QtCore.Qt.FramelessWindowHint |
            QtCore.Qt.WindowStaysOnTopHint |
            QtCore.Qt.Tool |
            QtCore.Qt.WindowTransparentForInput
        )

        self.setAttribute(QtCore.Qt.WA_TranslucentBackground)
        self.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)
        self.resize(self.circle_size, self.circle_size)

        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.update_position)
        self.timer.start(update_interval)

    def update_position(self):
        pos = QtGui.QCursor.pos()
        self.move(pos.x() - self.circle_size // 2, pos.y() - self.circle_size // 2)

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        painter.setBrush(QtGui.QBrush(QtGui.QColor(255, 0, 0, 100)))
        painter.setPen(QtCore.Qt.NoPen)
        painter.drawEllipse(0, 0, self.circle_size, self.circle_size)

if __name__ == "__main__":
    dcaro_app = QtWidgets.QApplication(sys.argv)
    overlay = dcaro_Overlay(circle_size=30, update_interval=5)
    overlay.show()

    # Test cursor overlay with this:
    """
    import pyautogui as pg
    import time 
    window_size = 75
    fs = 250
    pg.FAILSAFE = False
    pg.PAUSE = 1/(1.2 * fs)
    
    start = time.time() 
    for j in range(5):
        for i in range(window_size):
            pg.moveTo(i, i, duration=0)
    end = time.time()
    print(f"Execution time: {end - start:.4f} seconds")
    # Execution time must be little less than 1.5 seconds.
    """
    
    sys.exit(dcaro_app.exec_())
