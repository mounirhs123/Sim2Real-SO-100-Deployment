import time
import sys
from sts_servo import STSServoInterface

def test_motors():
    try:
        print("Connecting to COM9 at 1000000 baud...")
        sts = STSServoInterface('COM9', 1000000)
    except Exception as e:
        print(f"Failed to connect: {e}")
        sys.exit(1)

    print("Checking motor connections...")
    motor_ids = [1, 2, 5, 3, 4, 6]
    success_count = 0
    for mid in motor_ids:
        pos = sts.read_position(mid)
        if pos != -1:
            print(f"Motor {mid} connected. Position: {pos}")
            success_count += 1
        else:
            print(f"Motor {mid} FAILED to respond.")
            
    if success_count == 0:
        print("\nERROR: No motors responded. Check the 12V power supply or RX/TX wiring on the servo board.")
    else:
        print(f"\nSUCCESS: {success_count}/{len(motor_ids)} motors detected.")
        
    sts.close()

if __name__ == "__main__":
    test_motors()
