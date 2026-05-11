import json
import time
import numpy as np
# import onnxruntime as ort  # Legacy - no longer needed for ACT
import serial
from sts_servo import STSServoInterface

def rad_to_steps(rad):
    degrees = rad * (180.0 / np.pi)
    degrees = np.clip(degrees, -180.0, 180.0)
    return int(2048 + (degrees * 4096.0 / 360.0))

def steps_to_rad(steps):
    if steps < 0: return -9.99
    degrees = ((steps - 2048.0) * 360.0) / 4096.0
    return float(degrees * (np.pi / 180.0))

MOTOR_IDS = [1, 2, 5, 3, 4, 6]

class Sim2RealController:
    def __init__(self, config_path):
        print(f"Loading hardware config from {config_path}...")
        # Load Config
        with open(config_path, 'r') as f:
            self.config = json.load(f)
            
        self.action_scale = np.array(self.config['action_scale'])
        self.default_joints = np.array(self.config['default_joint_positions'])
        self.hardware_offsets = np.array(self.config['hardware_offsets'])
        self.joint_min = np.array(self.config['joint_limits_min'])
        self.joint_max = np.array(self.config['joint_limits_max'])

        # State Tracking
        self.prev_actions = np.zeros(6, dtype=np.float32)
        self.current_joints = np.zeros(6, dtype=np.float32)
        self.current_velocities = np.zeros(6, dtype=np.float32)
        self.last_joint_read_time = time.time()
        self.vel_alpha = 0.2  # EMA Filter constant for smooth velocity
        
        # Hardware Interface
        com_port = self.config.get('com_port', 'COM16')
        baud_rate = self.config.get('baud_rate', 115200)
        
        try:
            self.serial = STSServoInterface(com_port, 1000000, timeout=0.02)
            print(f"Connected directly to STS servos on {com_port} at 1000000 baud.")
            
            # Enable torque for all motors
            for mid in MOTOR_IDS:
                self.serial.enable_torque(mid)
                
        except Exception as e:
            print(f"Failed to connect to direct serial port {com_port}: {e}")
            self.serial = None
            print("WARNING: Running in offline/mock mode.")

    def update_hardware_state(self):
        """Reads position from all motors and updates current_joints."""
        if self.serial:
            new_joints = []
            for mid in MOTOR_IDS:
                pos_steps = self.serial.read_position(mid)
                rad = steps_to_rad(pos_steps) if pos_steps != -1 else -9.99
                new_joints.append(rad)
                
            new_joints = np.array(new_joints, dtype=np.float32)
            
            # If any are valid, compute velocity
            if not np.all(new_joints == -9.99):
                now = time.time()
                dt = now - self.last_joint_read_time
                if dt > 0.005:
                    raw_vels = (new_joints - self.current_joints) / dt
                    raw_vels = np.clip(raw_vels, -10.0, 10.0)
                    # Exponential Moving Average for smooth velocity
                    self.current_velocities = (self.vel_alpha * raw_vels) + ((1.0 - self.vel_alpha) * self.current_velocities)
                    self.last_joint_read_time = now
                self.current_joints = new_joints

    def read_hardware_state(self):
        """
        Returns:
            current_joints (array of 6): The actual motor angles/positions
            current_velocities (array of 6): The actual motor speeds
            end_effector_pose (array of 3): X, Y, Z of the gripper
        """
        # Read from serial buffer
        self.update_hardware_state()
        
        # Mock End-Effector pose for now unless ESP32 provides it
        end_effector_pose = np.zeros(3, dtype=np.float32) 
        
        return self.current_joints, self.current_velocities, end_effector_pose

    def send_hardware_command(self, target_joints):
        """
        Sends the 6 target joint positions to the motors via direct sync write.
        """
        if self.serial:
            servo_dict = {}
            for i, target_rad in enumerate(target_joints):
                mid = MOTOR_IDS[i]
                steps = rad_to_steps(target_rad)
                servo_dict[mid] = steps
            
            # Send sync write (speed 600)
            self.serial.sync_write_positions(servo_dict, speed=600)
        else:
            # Mock behavior: just pretend the arm moved there instantly
            self.current_joints = target_joints

    def run_step(self, target_object_pose):
        """
        Executes one 50Hz timestep.
        target_object_pose: [X, Y, Z, Qw, Qx, Qy, Qz]
        """
        # 1. Read State
        curr_joints, curr_vels, ee_pose = self.read_hardware_state()

        # 2. Construct Observation (Size 28)
        obs = np.concatenate([
            curr_joints,
            curr_vels,
            self.prev_actions,
            target_object_pose,
            ee_pose
        ]).astype(np.float32)

        # Ensure shape is [1, 28] for ONNX
        obs_tensor = np.expand_dims(obs, axis=0)

        # 3. Inference (Legacy ONNX code commented out)
        try:
            # outputs = self.session.run(None, {"obs": obs_tensor})
            # actions = outputs[0][0] # Shape [6]
            actions = self.prev_actions # Fallback for legacy script
            # Safety fallback if model produces NaN (due to out-of-distribution inputs)
            if np.isnan(actions).any() or np.isinf(actions).any():
                actions = self.prev_actions
        except Exception:
            actions = self.prev_actions

        # 4. Decode Actions (Sim2Real scaling)
        sim_target = self.default_joints + (actions * self.action_scale)

        # 5. Apply Hardware Offsets
        real_target = sim_target + self.hardware_offsets
        
        # 6. Safety Clamp
        real_target = np.clip(real_target, self.joint_min, self.joint_max)

        # 7. Send Command
        self.send_hardware_command(real_target)

        # 8. Update State
        self.prev_actions = actions
        
        return real_target, curr_joints

def calibrate_mode(controller):
    """
    Constantly reads and prints the joint positions from the robot.
    User can physically move the arm to find the min/max limits.
    """
    print("\n--- Calibration Mode ---")
    print("Physically move the robotic arm and observe the joint values.")
    print("Use these values to update 'joint_limits_min' and 'joint_limits_max' in hardware_config.json.")
    print("Press Ctrl+C to stop.\n")
    try:
        while True:
            controller.update_hardware_state()
            joints = controller.current_joints
            print(f"Current Joints (Radians/PWM): [ {', '.join([f'{j:6.2f}' for j in joints])} ]", end='\r')
            time.sleep(0.05)
    except KeyboardInterrupt:
        print("\nExiting calibration mode.")

def inference_mode(controller):
    """
    Runs the inference loop towards a user-defined target.
    """
    print("\n--- Inference Mode ---")
    print("First, let's sense a target position.")
    print("Move the arm to the desired TARGET position.")
    input("Press Enter when the arm is at the TARGET position...")
    
    # Read the current joints. (Since we lack forward kinematics right now, 
    # we just prompt the user for the XYZ target, but we could use a mock value)
    controller.update_hardware_state()
    print(f"Target Joints read as: {controller.current_joints}")
    
    print("\nNow move the arm back to the STARTING/REST position.")
    input("Press Enter when ready to start the policy...")
    
    # Target Pose (X, Y, Z, Qw, Qx, Qy, Qz)
    # Default quaternion for straight down: [1.0, 0.0, 0.0, 0.0]
    # We use a mock XYZ for now. You can adjust this to map the sensed joints to XYZ.
    target_x = float(input("Enter Target X (e.g. 0.3): ") or 0.3)
    target_y = float(input("Enter Target Y (e.g. 0.0): ") or 0.0)
    target_z = float(input("Enter Target Z (e.g. 0.05): ") or 0.05)
    
    target_object_pose = np.array([target_x, target_y, target_z, 1.0, 0.0, 0.0, 0.0], dtype=np.float32)
    
    print("\nStarting control loop (Press Ctrl+C to stop)...")
    try:
        while True:
            start_time = time.time()
            
            target_cmd, curr_joints = controller.run_step(target_object_pose)
            
            print(f"Cmd: {np.round(target_cmd, 3)} | Curr: {np.round(curr_joints, 3)}", end='\r')
            
            elapsed = time.time() - start_time
            sleep_time = max(0.0, 0.02 - elapsed)
            time.sleep(sleep_time)
            
    except KeyboardInterrupt:
        print("\nStopping inference loop.")

def keyboard_control_mode(controller):
    """
    Allows manual control of the robotic arm using the keyboard.
    """
    import msvcrt
    print("\n--- Keyboard Control Mode ---")
    print("Controls:")
    print("  1 / 2 : Joint 1 (Base)        | A / D")
    print("  3 / 4 : Joint 2 (Shoulder)    | W / S")
    print("  5 / 6 : Joint 3 (Elbow)       | R / F")
    print("  7 / 8 : Joint 4 (Wrist Pitch) | Up/Down Arrows")
    print("  9 / 0 : Joint 5 (Wrist Roll)  | Left/Right Arrows")
    print("  - / = : Joint 6 (Gripper)     | Q / E")
    print("  SPACE : Reset to Default Positions")
    print("  ESC   : Quit")
    
    print("Waiting for initial hardware state...")
    if controller.serial:
        controller.serial.reset_input_buffer()
        timeout = time.time() + 2.0
        while time.time() < timeout:
            controller.update_hardware_state()
            if not np.all(controller.current_joints == 0):
                break
            time.sleep(0.05)
            
    current_targets = controller.current_joints.copy()
    
    if np.all(current_targets == 0):
        current_targets = controller.default_joints + controller.hardware_offsets
        
    last_command_time = 0
    command_hz = 20 # Limit commands to 20Hz
    last_sent_targets = current_targets.copy()
    step_size = 0.05
    
    # Map keys to (joint_index, direction)
    key_map = {
        '1': (0, -1), '2': (0, 1), '3': (1, -1), '4': (1, 1),
        '5': (2, -1), '6': (2, 1), '7': (3, -1), '8': (3, 1),
        '9': (4, -1), '0': (4, 1), '-': (5, -1), '=': (5, 1),
        'a': (0, -1), 'd': (0, 1), 'w': (1, -1), 's': (1, 1),
        'r': (2, -1), 'f': (2, 1), 'q': (5, -1), 'e': (5, 1),
    }
    
    try:
        while True:
            # 1. Check for Keyboard Input
            changed = False
            if msvcrt.kbhit():
                key_bytes = msvcrt.getch()
                if key_bytes in (b'\x00', b'\xe0'):
                    arrow = msvcrt.getch()
                    if arrow == b'H': current_targets[3] += step_size
                    elif arrow == b'P': current_targets[3] -= step_size
                    elif arrow == b'K': current_targets[4] -= step_size
                    elif arrow == b'M': current_targets[4] += step_size
                    changed = True
                    while msvcrt.kbhit(): msvcrt.getch() # Drain repeat keys
                else:
                    key = key_bytes.decode('utf-8', errors='ignore').lower()
                    if key in key_map:
                        joint_idx, direction = key_map[key]
                        current_targets[joint_idx] += direction * step_size
                        changed = True
                        while msvcrt.kbhit(): msvcrt.getch() # Drain repeat keys
                    elif key == ' ':
                        current_targets = controller.default_joints + controller.hardware_offsets
                        changed = True
                    elif key == '\x1b': break

            # 2. Safety Clamp
            current_targets = np.clip(current_targets, controller.joint_min, controller.joint_max)

            # 3. Rate-limited Send (only if changed or periodic keep-alive)
            now = time.time()
            if changed and (now - last_command_time > 1.0/command_hz):
                controller.send_hardware_command(current_targets)
                last_command_time = now
                last_sent_targets = current_targets.copy()

            # 4. Read Feedback and Print Status
            controller.update_hardware_state()
            status = f"Targets: {np.round(current_targets, 2)} | Actual: {np.round(controller.current_joints, 2)}"
            print(f"\r{status}".ljust(110), end="")
            
            time.sleep(0.01)
    except KeyboardInterrupt:
        print("\nExiting Keyboard Control Mode.")

if __name__ == "__main__":
    controller = Sim2RealController("hardware_config.json")
    
    print("\n--- Sim2Real Menu ---")
    print("1. Calibration Mode (Read Motor Ranges)")
    print("2. Inference Mode (Sense & Move to Target)")
    print("3. Keyboard Control Mode (Manual Teleop)")
    
    choice = input("Select an option (1, 2, or 3): ").strip()
    if choice == '1':
        calibrate_mode(controller)
    elif choice == '2':
        inference_mode(controller)
    elif choice == '3':
        keyboard_control_mode(controller)
    else:
        print("Invalid choice. Exiting.")
