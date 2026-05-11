import time
import argparse
import os
import numpy as np
import cv2
import h5py
import threading
from sim2real_deploy import Sim2RealController
from ultralytics import YOLO
from pynput import keyboard

# Global set to track pressed keys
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

# ─── Threaded Camera ─────────────────────────────────────────────────────────
class ThreadedCamera:
    def __init__(self, src=0):
        self.src = src
        self.cap = cv2.VideoCapture(src)
        self.grabbed, self.frame = self.cap.read()
        self.read_lock = threading.Lock()
        self.running = True
        self.thread = threading.Thread(target=self.update, args=())
        self.thread.daemon = True
        self.thread.start()

    def update(self):
        while self.running:
            grabbed, frame = self.cap.read()
            if grabbed:
                with self.read_lock:
                    self.grabbed = grabbed
                    self.frame = frame
            else:
                time.sleep(0.1)

    def read(self):
        with self.read_lock:
            if self.frame is None:
                return False, None
            return self.grabbed, self.frame.copy()

    def stop(self):
        self.running = False
        if hasattr(self, 'thread') and self.thread.is_alive():
            self.thread.join()
        self.cap.release()

def save_episode(data_dir, episode_data, cube_pos, h, w):
    existing = [f for f in os.listdir(data_dir) if f.endswith('.hdf5')]
    ep_num = len(existing)
    save_path = os.path.join(data_dir, f"episode_{ep_num}.hdf5")

    images = np.array([d['image'] for d in episode_data], dtype=np.uint8)
    qpos = np.array([d['qpos'] for d in episode_data], dtype=np.float32)
    action = np.array([d['action'] for d in episode_data], dtype=np.float32)
    qvel = np.zeros_like(qpos)

    with h5py.File(save_path, 'w') as root:
        root.attrs['sim'] = False
        root.attrs['cube_x'] = float(cube_pos[0])
        root.attrs['cube_y'] = float(cube_pos[1])
        obs = root.create_group('observations')
        img_grp = obs.create_group('images')
        img_grp.create_dataset('front', data=images, chunks=(1, h, w, 3))
        obs.create_dataset('qpos', data=qpos)
        obs.create_dataset('qvel', data=qvel)
        root.create_dataset('action', data=action)

    print(f"\n[SAVED] Episode {ep_num} -> {save_path} ({len(episode_data)} steps)")

def main():
    parser = argparse.ArgumentParser(description="Advanced Keyboard Teleop Recorder for SO-100")
    parser.add_argument('--task', type=str, default='so100_pick_keyboard', help='Task name')
    parser.add_argument('--hz', type=int, default=50, help='Recording frequency (Hz)')
    args = parser.parse_args()

    CAM_WIDTH, CAM_HEIGHT = 320, 240
    CAMERA_URL = "http://192.168.100.53:8080/video"
    YOLO_PATH = r"C:\Users\123hm\Downloads\SAM-Auto-Labeler-for-YOLOv8-main\SAM-Auto-Labeler-for-YOLOv8-main\runs\detect\runs\cube_detector-5\weights\best.pt"
    DATA_DIR = os.path.join("data", args.task)
    os.makedirs(DATA_DIR, exist_ok=True)

    # ── Init Hardware ────────────────────────────────────────────────────────
    controller = Sim2RealController("hardware_config.json")
    
    # ── Init Camera & YOLO ───────────────────────────────────────────────────
    cam = ThreadedCamera(CAMERA_URL)
    yolo_model = YOLO(YOLO_PATH)

    # ── Init Keyboard Listener ───────────────────────────────────────────────
    listener = keyboard.Listener(on_press=on_press, on_release=on_release)
    listener.start()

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
    timeout = time.time() + 3.0
    while time.time() < timeout:
        controller.update_hardware_state()
        if not np.all(controller.current_joints == 0) and not np.any(controller.current_joints <= -9.0):
            break
        time.sleep(0.05)

    current_targets = controller.current_joints.copy()
    step_size = 0.02 # Faster step for 50Hz recording
    recording = False
    episode_data = []
    locked_cube_pos = np.array([0.5, 0.5], dtype=np.float32)

    print("\n" + "="*52)
    print(" 🕹️ ADVANCED KEYBOARD TELEOP RECORDER (Multi-Key) ")
    print("="*52)
    print(" Controls:")
    print("   1-6 / WASD / Arrows : Move Arm")
    print("   R : START/STOP Recording Episode")
    print("   S : SAVE Current Episode")
    print("   SPACE: Reset Arm")
    print("   ESC: QUIT")
    print("="*52)

    try:
        while True:
            start_loop = time.time()
            
            # 1. Capture and Process Frame
            grabbed, frame = cam.read()
            if not grabbed or frame is None:
                continue
            
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            frame_rgb = cv2.resize(frame_rgb, (CAM_WIDTH, CAM_HEIGHT))
            display = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR)

            # 2. Process Keyboard Input
            changed = False
            for key in list(pressed_keys):
                if key in key_map:
                    idx, direction = key_map[key]
                    current_targets[idx] += direction * (step_size * (20.0 / args.hz))
                    changed = True
                elif key == 'r':
                    if not recording:
                        print(f"\n[REC] Detecting cube...")
                        results = yolo_model(frame_rgb, conf=0.1, verbose=False)
                        if len(results) > 0 and len(results[0].boxes) > 0:
                            box = results[0].boxes[0]
                            xyxy = box.xyxy[0].cpu().numpy()
                            cx = (xyxy[0] + xyxy[2]) / 2 / CAM_WIDTH
                            cy = (xyxy[1] + xyxy[3]) / 2 / CAM_HEIGHT
                            locked_cube_pos = np.array([cx, cy], dtype=np.float32)
                        
                        print(f"[REC] Started episode! Cube at: {locked_cube_pos}")
                        recording = True
                        episode_data = []
                    else:
                        print("\n[STOP] Paused recording.")
                        recording = False
                    pressed_keys.discard('r')
                elif key == 's':
                    if len(episode_data) > 0:
                        save_episode(DATA_DIR, episode_data, locked_cube_pos, CAM_HEIGHT, CAM_WIDTH)
                        episode_data = []
                        recording = False
                    pressed_keys.discard('s')
                elif key == 'space':
                    current_targets = controller.default_joints + controller.hardware_offsets
                    changed = True
                elif key == 'esc':
                    raise KeyboardInterrupt

            # 3. Safety & Hardware
            current_targets = np.clip(current_targets, controller.joint_min, controller.joint_max)
            controller.update_hardware_state()
            curr_joints = controller.current_joints.copy()

            if np.any(curr_joints <= -9.0):
                if recording:
                    print("\n[!] HARDWARE ERROR (-9.99). Aborting recording!")
                    recording = False
                    episode_data = []
                continue

            # 4. Record
            if recording:
                episode_data.append({
                    'image': frame_rgb,
                    'qpos': np.concatenate([curr_joints, locked_cube_pos]),
                    'action': np.concatenate([current_targets, locked_cube_pos])
                })
                cv2.putText(display, f"RECORDING: {len(episode_data)}", (10, 30), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

            # 5. Control Hardware
            if changed:
                controller.send_hardware_command(current_targets)

            # 6. UI Status
            status = f"T:{np.round(current_targets, 2)} | A:{np.round(curr_joints, 2)}"
            print(f"\r{status}", end="", flush=True)
            
            cv2.imshow("Advanced Teleop Recorder", display)
            cv2.waitKey(1)

            # Frequency control
            elapsed = time.time() - start_loop
            time.sleep(max(0.001, (1.0/args.hz) - elapsed))

    except KeyboardInterrupt:
        print("\nExiting.")
    finally:
        listener.stop()
        cam.stop()
        cv2.destroyAllWindows()

if __name__ == "__main__":
    main()
