import serial
import time

try:
    ser = serial.Serial('COM9', 115200, timeout=0.1)
    print("Opened COM9, listening...")
    
    start_time = time.time()
    while time.time() - start_time < 5:
        if ser.in_waiting:
            print(ser.read(ser.in_waiting))
    
    ser.close()
except Exception as e:
    print(f"Error: {e}")
