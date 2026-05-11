import time
import numpy as np
import os
from sim2real_deploy import Sim2RealController
from pynput import keyboard

# Track pressed keys
pressed_keys = set()

def on_press(key):
    try:
        if hasattr(key, 'char') and key.char:
            pressed_keys.add(key.char.lower())
        elif hasattr(key, 'vk') and 96 <= key.vk <= 105:
            pressed_keys.add(str(key.vk - 96))
        else:
            k = str(key).replace("Key.", "")
            pressed_keys.add(k)
    except:
        pass

def on_release(key):
    try:
        if hasattr(key, 'char') and key.char:
            pressed_keys.discard(key.char.lower())
        elif hasattr(key, 'vk') and 96 <= key.vk <= 105:
            pressed_keys.discard(str(key.vk - 96))
        else:
            k = str(key).replace("Key.", "")
            pressed_keys.discard(k)
    except:
        pass

def main():
    print("Initializing Sim2Real Controller for Manual Keyboard Control...")
    controller = Sim2RealController("hardware_config.json")
    
    # Start listener
    listener = keyboard.Listener(on_press=on_press, on_release=on_release)
    listener.start()

    print("\n--- Advanced Keyboard Control Mode (Multi-Key Enabled) ---")
    print("Hold multiple keys to move multiple joints at once!")
    
    # Map keys to (joint_index, direction)
    key_map = {
        '1': (0, -1), '2': (0, 1), '3': (1, -1), '4': (1, 1),
        '5': (2, -1), '6': (2, 1), '7': (3, -1), '8': (3, 1),
        '9': (4, -1), '0': (4, 1), '-': (5, -1), '+': (5, 1),
        'a': (0, -1), 'd': (0, 1), 'w': (1, -1), 's': (1, 1),
        'r': (2, -1), 'f': (2, 1), 'q': (5, -1), 'e': (5, 1),
        'up': (3, 1), 'down': (3, -1), 'left': (4, -1), 'right': (4, 1)
    }

    print("Waiting for initial hardware state...")
    if controller.serial:
        for _ in range(10):
            controller.update_hardware_state()
            if not np.all(controller.current_joints == 0) and not np.any(controller.current_joints == -9.99):
                break
            time.sleep(0.1)

    current_targets = controller.current_joints.copy()
    if np.all(current_targets == 0) or np.any(current_targets == -9.99):
        current_targets = controller.default_joints + controller.hardware_offsets
        
    step_size = 0.012
    command_hz = 60 # Smooth 60Hz (Game-like)
    
    try:
        while True:
            start_loop = time.time()
            changed = False
            
            # Process all currently pressed keys
            for key in list(pressed_keys):
                if key in key_map:
                    idx, direction = key_map[key]
                    current_targets[idx] += direction * (step_size * 0.4) # scaled for 60Hz
                    changed = True
                elif key == 'space':
                    current_targets = controller.default_joints + controller.hardware_offsets
                    changed = True
                elif key == 'esc':
                    raise KeyboardInterrupt

            # Safety Clamp
            current_targets = np.clip(current_targets, controller.joint_min, controller.joint_max)

            # Send Command
            if changed:
                controller.send_hardware_command(current_targets)

            # Read Feedback and Print Status
            controller.update_hardware_state()
            status = f"T:{np.round(current_targets, 2)} | A:{np.round(controller.current_joints, 2)}"
            # Clear line and print at start
            print(f"\r{status}", end="", flush=True)
            
            elapsed = time.time() - start_loop
            time.sleep(max(0.001, (1.0/command_hz) - elapsed))

    except KeyboardInterrupt:
        print("\nExiting Keyboard Control Mode.")
    finally:
        listener.stop()

if __name__ == "__main__":
    main()
