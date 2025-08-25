# dcaro script to call inside a subprocess
# started: 07-Apr-2025
# last edited: 07-Apr-2025

"""
import pyautogui as pg
import sys
pg.PAUSE = 0

x = int(sys.argv[1])
y = int(sys.argv[2])

pg.moveTo(x, y)
"""
# Turns out this way adds too much delay an its not suitable for a real-time application. 
# Now I'll try a different approach (insane)

from socket import *
import pyautogui as pg

window_size = 75
fs = 250
pg.FAILSAFE = False
pg.PAUSE = 1/(1.2 * fs)

def dcaro_server(host='0.0.0.0', port=9000):
    socket_here = socket(AF_INET, SOCK_STREAM)
    socket_here.bind((host, port))
    socket_here.listen(0)
    print(f"dcaro server listening on {host}:{port}")

    while True:
        socket_there, addr = socket_here.accept()
        try:
            while True:
                data = socket_there.recv(1024)
                if not data:
                    break
        
                command = data.decode('utf-8').strip()
                print("Received command:", command)
                parts = command.split()
                if parts[0].lower() == 'move' and len(parts) >= 3:
                    x = int(parts[1])
                    y = int(parts[2])
                    pg.moveTo(x, y, duration=0)
                    socket_there.sendall(b"OK")
                else:
                    socket_there.sendall(b"Invalid command")
        except Exception as e:
            try:
                socket_there.sendall(f"Error: {e}".encode('utf-8'))
            except:
                pass
        finally:
            socket_there.close()

if __name__ == "__main__":
    dcaro_server()