import time
import argparse
import os
import numpy as np
import cv2
import h5py
import threading
from sim2real_deploy import Sim2RealController
from ultralytics import YOLO 

# ─── Threaded Camera ─────────────────────────────────────────────────────────
class ThreadedCamera:
    def __init__(self, src=0):
        self.cap = cv2.VideoCapture(src)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self.grabbed, self.frame = self.cap.read()
        self.started = False
        self.read_lock = threading.Lock()

    def start(self):
        if self.started:
            return None
        self.started = True
        self.thread = threading.Thread(target=self.update, args=())
        self.thread.daemon = True
        self.thread.start()
        return self

    def update(self):
        while self.started:
            grabbed, frame = self.cap.read()
            if grabbed:
                with self.read_lock:
                    self.grabbed = grabbed
                    self.frame = frame

    def read(self):
        with self.read_lock:
            if self.frame is None:
                return False, None
            return self.grabbed, self.frame.copy()

    def stop(self):
        self.started = False
        if self.thread.is_alive():
            self.thread.join()

    def isOpened(self):
        return self.cap.isOpened()


# ─── Main ─────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Kinesthetic Waypoint Recorder for SO-100")
    parser.add_argument('--num_episodes', type=int, default=30, help='Number of episodes to record')
    parser.add_argument('--task', type=str, default='so100_pick', help='Task name (used for output folder)')
    parser.add_argument('--waypoints', type=int, default=12, help='Number of waypoints per episode')
    args = parser.parse_args()

    TOTAL_WAYPOINTS = args.waypoints
    CAM_WIDTH, CAM_HEIGHT = 640, 480
    CAMERA_URL = "http://192.168.100.53:8080/video"
    YOLO_PATH = r"C:\Users\123hm\Downloads\SAM-Auto-Labeler-for-YOLOv8-main\SAM-Auto-Labeler-for-YOLOv8-main\runs\detect\runs\cube_detector-5\weights\best.pt"
    DATA_DIR = os.path.join("data", args.task)
    os.makedirs(DATA_DIR, exist_ok=True)

    # ── Init Hardware ────────────────────────────────────────────────────────
    print("Initializing Hardware...")
    controller = Sim2RealController("hardware_config.json")
    if not controller.serial:
        print("Hardware not connected. Exiting.")
        return

    # ── Init Camera & YOLO ───────────────────────────────────────────────────
    print(f"Opening IP Camera: {CAMERA_URL}...")
    cam = ThreadedCamera(CAMERA_URL).start()
    print(f"Loading YOLO from {YOLO_PATH}...")
    yolo_model = YOLO(YOLO_PATH)

    # ─────────────────────────────────────────────────────────────────────────
    print(f"\n{'='*52}")
    print(f"  Recording {args.num_episodes} episode(s) | Task: '{args.task}'")
    print(f"  {TOTAL_WAYPOINTS} waypoints per episode")
    print(f"  Saving to: {DATA_DIR}/")
    print(f"{'='*52}\n")

    for ep_idx in range(args.num_episodes):
        print(f"\n{'='*52}")
        print(f"  EPISODE {ep_idx + 1} / {args.num_episodes}")
        print(f"{'='*52}")

        # ── Step 1: Live YOLO preview — press ENTER to lock ─────────────────
        print("\n[YOLO] Live detection running. Verify the cube is detected.")
        print("  - Press ENTER in this terminal to lock the BEST (green) detection.")
        print("  - OR: CLICK on the cube in the window to lock its position directly.")
        
        locked_cube_pos = None
        current_best = None
        all_boxes = []

        def on_mouse(event, x, y, flags, param):
            nonlocal locked_cube_pos, all_boxes
            if event == cv2.EVENT_LBUTTONDOWN:
                # Check if click is inside ANY detected box
                for cx, cy, x1, y1, x2, y2 in all_boxes:
                    if x1 <= x <= x2 and y1 <= y <= y2:
                        locked_cube_pos = np.array([cx / CAM_WIDTH, cy / CAM_HEIGHT], dtype=np.float32)
                        return
                # Otherwise, lock exactly where they clicked
                locked_cube_pos = np.array([x / CAM_WIDTH, y / CAM_HEIGHT], dtype=np.float32)

        cv2.namedWindow("Waypoint Recorder - YOLO Preview")
        cv2.setMouseCallback("Waypoint Recorder - YOLO Preview", on_mouse)

        while locked_cube_pos is None:
            _, frame = cam.read()
            if frame is None:
                continue

            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            frame_rgb = cv2.resize(frame_rgb, (CAM_WIDTH, CAM_HEIGHT))

            results = yolo_model(frame_rgb, conf=0.1, verbose=False, device='cpu')
            h, w = frame_rgb.shape[:2]
            display = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR)
            current_best = None
            all_boxes = []

            for r in results:
                for box in r.boxes:
                    x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int)
                    conf = float(box.conf[0])
                    cls  = int(box.cls[0])
                    bw, bh = x2 - x1, y2 - y1
                    cx, cy = (x1+x2)//2, (y1+y2)//2

                    if bw > 10 and bh > 10:
                        all_boxes.append((cx, cy, x1, y1, x2, y2))
                        # Keep the highest-confidence detection as "current best"
                        if current_best is None or conf > current_best[2]:
                            current_best = (cx, cy, conf, x1, y1, x2, y2)

                        # Draw ALL detections so user can verify
                        cv2.rectangle(display, (x1, y1), (x2, y2), (0, 200, 255), 2)
                        cv2.putText(display, f"cls:{cls} {conf:.2f}", (x1, y1 - 6),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 200, 255), 1)

            if current_best is not None:
                cx, cy, conf, x1, y1, x2, y2 = current_best
                cv2.rectangle(display, (x1, y1), (x2, y2), (0, 255, 0), 3)
                cv2.circle(display, (cx, cy), 8, (0, 255, 0), -1)
                cv2.putText(display, f"BEST  X={cx/w:.3f} Y={cy/h:.3f}", (x1, y1 - 20),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 0), 2)

            cv2.putText(display, "Click CUBE or Press ENTER on this window", (10, CAM_HEIGHT - 12),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)
            cv2.imshow("Waypoint Recorder - YOLO Preview", display)
            key = cv2.waitKey(1)

            if key == 13 or key == 10: # Touche ENTER dans la fenêtre OpenCV
                if current_best is not None:
                    cx, cy, _, _, _, _, _ = current_best
                    locked_cube_pos = np.array([cx / w, cy / h], dtype=np.float32)
                else:
                    print("[!] No object detected yet. Place the cube in frame and try again.")


        print(f"[LOCKED] Cube at: X={locked_cube_pos[0]:.3f}, Y={locked_cube_pos[1]:.3f}")

        # ── Step 2: Record Waypoints ─────────────────────────────────────────
        print(f"\nMove the arm and press ENTER for each of the {TOTAL_WAYPOINTS} positions.\n")

        recorded_joints = []
        recorded_cube   = []
        recorded_frames = []

        try:
            for i in range(TOTAL_WAYPOINTS):
                input(f"  [{i+1}/{TOTAL_WAYPOINTS}] Press ENTER to record: ")

                # Flush and re-read serial to get fresh joint state
                controller.serial.reset_input_buffer()
                end_time = time.time() + 0.5
                while time.time() < end_time:
                    controller.update_hardware_state()
                    time.sleep(0.01)

                joints = controller.current_joints.copy()
                
                if np.any(joints <= -9.0):
                    print("\n[!] HARDWARE ERROR DETECTED (-9.99). Cannot record waypoint.")
                    continue

                # Capture current camera frame for this waypoint
                _, frame = cam.read()
                if frame is not None:
                    frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    frame_rgb = cv2.resize(frame_rgb, (CAM_WIDTH, CAM_HEIGHT))
                    
                    # Update display so user knows camera is still running
                    display = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR)
                    cv2.putText(display, f"Recording Waypoint {i+1}/{TOTAL_WAYPOINTS}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
                    cv2.imshow("Waypoint Recorder - YOLO Preview", display)
                    cv2.waitKey(1)
                else:
                    frame_rgb = np.zeros((CAM_HEIGHT, CAM_WIDTH, 3), dtype=np.uint8)

                recorded_joints.append(joints)
                recorded_cube.append(locked_cube_pos.copy())
                recorded_frames.append(frame_rgb)

                arr = ", ".join([f"{x:5.2f}" for x in joints])
                print(f"         Recorded: [{arr}]")

        except KeyboardInterrupt:
            print("\n[!] Episode aborted by user.")
            continue

        if len(recorded_joints) < TOTAL_WAYPOINTS:
            print(f"[!] Only {len(recorded_joints)} waypoints captured. Skipping save.")
            continue

        # ── Step 3: Save HDF5 ────────────────────────────────────────────────
        existing = [f for f in os.listdir(DATA_DIR) if f.endswith('.hdf5')]
        ep_num   = len(existing)
        save_path = os.path.join(DATA_DIR, f"episode_{ep_num}.hdf5")

        joints_arr  = np.array(recorded_joints,  dtype=np.float32)  # (T, 6)
        cube_arr    = np.array(recorded_cube,    dtype=np.float32)  # (T, 2)
        qpos_arr    = np.concatenate([joints_arr, cube_arr], axis=1)  # (T, 8)
        qvel_arr    = np.zeros_like(qpos_arr)                          # (T, 8)
        action_arr  = qpos_arr.copy()                                   # (T, 8)
        images_arr  = np.array(recorded_frames, dtype=np.uint8)        # (T, H, W, 3)
        T = len(recorded_joints)

        with h5py.File(save_path, 'w', rdcc_nbytes=1024**2*2) as root:
            root.attrs['sim'] = False
            root.attrs['cube_x'] = float(locked_cube_pos[0])
            root.attrs['cube_y'] = float(locked_cube_pos[1])
            obs = root.create_group('observations')
            img_grp = obs.create_group('images')
            img_grp.create_dataset('front', data=images_arr,
                                   chunks=(1, CAM_HEIGHT, CAM_WIDTH, 3))
            obs.create_dataset('qpos',   data=qpos_arr)
            obs.create_dataset('qvel',   data=qvel_arr)
            root.create_dataset('action', data=action_arr)

        print(f"\n[SAVED] Episode {ep_num} → {save_path}")
        print(f"        Shape: qpos={qpos_arr.shape}, images={images_arr.shape}")

        if ep_idx < args.num_episodes - 1:
            input("\n>>> Place the cube in a NEW position, then press ENTER to start next episode... ")

    cv2.destroyAllWindows()
    cam.stop()
    print("\n All episodes recorded!")


if __name__ == "__main__":
    main()
