import time
import numpy as np
from sim2real_deploy import Sim2RealController

def main():
    print("Initializing Hardware for Auto Sweep...")
    controller = Sim2RealController("policy.onnx", "hardware_config.json")
    
    if not controller.serial:
        print("Hardware not connected. Exiting.")
        return

    controller.serial.reset_input_buffer()
    print("\nReading initial position...")
    
    # Drain the buffer for 1 second to ensure we have the absolute latest hardware reading
    end_read_time = time.time() + 1.0
    while time.time() < end_read_time:
        controller.update_hardware_state()
        time.sleep(0.01)
        
    initial_joints = controller.current_joints.copy()
    print(f"Initial Joints (rad): {np.round(initial_joints, 3)}")
    
    # Check if initial position is outside the safety limits!
    for i in range(6):
        if initial_joints[i] < controller.joint_min[i] or initial_joints[i] > controller.joint_max[i]:
            print(f"\n[!] WARNING: Joint {i} starting position ({initial_joints[i]:.3f}) is OUTSIDE the safety limits in hardware_config.json!")
            print(f"    The ESP32 firmware will CLAMP this joint when trying to return to the initial position.")
            print(f"    Limit is between {controller.joint_min[i]:.3f} and {controller.joint_max[i]:.3f}")
    
    # 20 degrees range means +/- 10 degrees from current
    sweep_rad = 10.0 * np.pi / 180.0
    steps = 40  # Number of steps per sweep direction
    delay = 0.05 # 20Hz update rate for smooth sweep
    
    def smooth_sweep(joint_idx, target_offset_rad):
        print(f"Sweeping Joint {joint_idx} by {np.degrees(target_offset_rad):.1f} degrees...")
        start_val = initial_joints[joint_idx]
        target_val = start_val + target_offset_rad
        
        # Move to target
        for i in range(steps):
            fraction = (i + 1) / steps
            current_target = initial_joints.copy()
            current_target[joint_idx] = start_val + (target_offset_rad * fraction)
            controller.send_hardware_command(current_target)
            time.sleep(delay)
            
        # Move back to start
        for i in range(steps):
            fraction = (i + 1) / steps
            current_target = initial_joints.copy()
            current_target[joint_idx] = target_val - (target_offset_rad * fraction)
            controller.send_hardware_command(current_target)
            time.sleep(delay)

    print("\n--- Starting Sweep (20 Degree Range) ---")
    
    # 1. Sweep Base (ID 1 / Joint 0) - Right then Left
    # Right (+10 deg)
    smooth_sweep(joint_idx=0, target_offset_rad=sweep_rad)
    # Left (-10 deg)
    smooth_sweep(joint_idx=0, target_offset_rad=-sweep_rad)
    
    time.sleep(0.5)
    
    # 2. Sweep Shoulder (ID 2 / Joint 1) - Up then Down
    # Up (+10 deg)
    smooth_sweep(joint_idx=1, target_offset_rad=sweep_rad)
    # Down (-10 deg)
    smooth_sweep(joint_idx=1, target_offset_rad=-sweep_rad)

    print("\nReturning to exact initial position...")
    controller.send_hardware_command(initial_joints)
    time.sleep(1.5)  # Wait for arm to physically reach the position before closing serial port!
    print("Sweep complete!")

if __name__ == "__main__":
    main()
