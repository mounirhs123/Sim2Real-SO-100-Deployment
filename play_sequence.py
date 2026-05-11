import time
import numpy as np
from sim2real_deploy import Sim2RealController

def main():
    print("Initializing Hardware for Sequence Playback...")
    controller = Sim2RealController("hardware_config.json")
    
    if not controller.serial:
        print("Hardware not connected. Exiting.")
        return

    # Flush the serial buffer and read the real current position
    if controller.serial:
        controller.serial.reset_input_buffer()
        
    print("\nReading initial position...")
    success = False
    timeout = time.time() + 3.0
    while time.time() < timeout:
        controller.update_hardware_state()
        if not np.all(controller.current_joints == 0) and not np.any(controller.current_joints <= -9.0):
            success = True
            break
        time.sleep(0.05)
        
    if not success:
        print("[!] ERROR: Could not read valid initial position from arm (-9.99).")
        print("Check hardware connection and 12V power supply. Exiting.")
        return
        
    current_pos = controller.current_joints.copy()
    print(f"Start Position: {np.round(current_pos, 3)}")

    # The user's sequence of targets (in radians)
    sequence = [
        np.array([ -0.12,  1.05, -0.86,  2.11,  1.56, -1.76], dtype=np.float32),
        np.array([ -0.11,  1.11, -1.11,  2.11,  1.56, -1.76], dtype=np.float32),
        np.array([  0.76,  2.10, -1.64,  2.11,  1.56, -1.76], dtype=np.float32),
        np.array([  0.75,  2.10, -1.61,  2.11,  1.56, -0.78], dtype=np.float32),
        np.array([  0.75,  2.70, -1.61,  2.11,  1.56, -0.78], dtype=np.float32),
        np.array([  0.76,  2.69, -1.57,  2.10,  1.56, -1.47], dtype=np.float32),
        np.array([  0.76,  1.64, -1.66,  2.11,  1.56, -1.47], dtype=np.float32),
        np.array([ -1.51,  1.36, -1.22,  2.11,  1.57, -1.47], dtype=np.float32),
        np.array([ -1.52,  3.09, -2.14,  2.10,  1.56, -1.47], dtype=np.float32),
        np.array([ -1.56,  3.09, -2.14,  2.11,  1.57, -1.17], dtype=np.float32),
        np.array([ -0.00,  1.16, -0.86,  1.84,  1.56, -1.72], dtype=np.float32)
    ]
    
    # "Medium Speed" Configuration
    duration_per_move = 3.0  # seconds it takes to travel to the next point
    update_rate = 50         # 50 Hz commands
    steps = int(duration_per_move * update_rate)
    delay = 1.0 / update_rate

    print("\n--- Starting Sequence Playback ---")
    
    for i, target_pos in enumerate(sequence):
        print(f"\nMoving to Position {i+1}: {target_pos}")
        
        # We will interpolate from the current position to the new target
        # so the arm moves smoothly over the defined duration.
        start_pos = current_pos.copy()
        
        for step in range(steps):
            fraction = (step + 1) / steps
            interpolated_target = start_pos + (target_pos - start_pos) * fraction
            
            # Send the interpolated target to the arm
            controller.send_hardware_command(interpolated_target)
            time.sleep(delay)
            
        # Update our current position tracker to the target we just reached
        current_pos = target_pos.copy()
        
        # Pause briefly at each waypoint
        time.sleep(1.0)
        
    print("\nSequence complete!")

if __name__ == "__main__":
    main()
