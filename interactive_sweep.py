import time
import msvcrt
import numpy as np
from sim2real_deploy import Sim2RealController

def main():
    print("Initializing Sim2Real Controller...")
    controller = Sim2RealController("policy.onnx", "hardware_config.json")
    
    # Default Starting Target
    target_x = 0.3
    target_y = 0.0
    target_z = 0.05
    step_size = 0.01  # Move 1cm per keypress
    
    print("\n" + "="*50)
    print(" INTERACTIVE X-Y-Z SWEEP MODE ")
    print("="*50)
    print("Controls:")
    print("  W / S : Increase / Decrease X (Forward/Backward)")
    print("  A / D : Increase / Decrease Y (Left/Right)")
    print("  Q / E : Increase / Decrease Z (Up/Down)")
    print("  ESC   : Quit")
    print("="*50)
    
    input("Press Enter to start moving the arm...")
    
    # Empty serial buffer to start fresh
    if controller.serial:
        controller.serial.reset_input_buffer()
        
    try:
        while True:
            start_time = time.time()
            
            # 1. Check for Keyboard Input
            if msvcrt.kbhit():
                key = msvcrt.getch().decode('utf-8', errors='ignore').lower()
                
                if key == 'w':
                    target_x += step_size
                elif key == 's':
                    target_x -= step_size
                elif key == 'a':
                    target_y += step_size
                elif key == 'd':
                    target_y -= step_size
                elif key == 'q':
                    target_z += step_size
                elif key == 'e':
                    target_z -= step_size
                elif key == '\x1b': # ESC key
                    print("\nExiting...")
                    break
                    
            # 2. Construct Target Pose [X, Y, Z, Qw, Qx, Qy, Qz]
            target_pose = np.array([target_x, target_y, target_z, 1.0, 0.0, 0.0, 0.0], dtype=np.float32)
            
            # 3. Run Policy Step
            target_cmd, curr_joints = controller.run_step(target_pose)
            
            # 4. Check if targets hit safety limits
            limit_warning = ""
            if np.any(target_cmd == controller.joint_min) or np.any(target_cmd == controller.joint_max):
                limit_warning = " [WARNING: REACHED SOFTWARE JOINT LIMIT]"
                
            # 5. Display Status
            status = f"Target (X:{target_x:.3f}, Y:{target_y:.3f}, Z:{target_z:.3f}) | Cmd: {np.round(target_cmd, 2)}{limit_warning}"
            print(f"\r{status}".ljust(80), end="")
            
            # 6. Maintain 50Hz (0.02s per loop)
            elapsed = time.time() - start_time
            sleep_time = max(0.0, 0.02 - elapsed)
            time.sleep(sleep_time)
            
    except KeyboardInterrupt:
        print("\nStopping interactive mode.")

if __name__ == "__main__":
    main()
