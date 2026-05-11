import h5py
import cv2
import glob
import os
import numpy as np

data_dir = "data/so100_pick"
files = sorted(glob.glob(os.path.join(data_dir, "*.hdf5")))

if not files:
    print(f"No HDF5 files found in {data_dir}. Check the path.")
    exit()

print("========================================")
print("🕹️ CONTROLS:")
print(" - Press 'SPACE' or any key: Next frame")
print(" - Press 'N': Skip to next episode")
print(" - Press 'Q': Quit viewer")
print("========================================\n")

for file in files:
    print(f"📂 Opening: {os.path.basename(file)}")
    with h5py.File(file, 'r') as f:
        cam_names = list(f['/observations/images/'].keys())
        if not cam_names:
            print("No images found in this file.")
            continue
            
        cam_name = cam_names[0]
        images = f[f'/observations/images/{cam_name}'][()]
        qpos = f['/observations/qpos'][()]
        
        print(f"   Contains {len(images)} frames.")
        
        for i in range(len(images)):
            img = images[i]
            # Convert RGB to BGR for OpenCV
            img_bgr = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
            
            # Put text on image to show frame number
            cv2.putText(img_bgr, f"Ep: {os.path.basename(file)} | Step: {i+1}/{len(images)}", 
                        (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            
            # Show the Cube position if it exists (usually the last 2 values in qpos)
            if qpos.shape[1] >= 8:
                cube_x, cube_y = qpos[i, 6], qpos[i, 7]
                cv2.putText(img_bgr, f"Cube: ({cube_x:.2f}, {cube_y:.2f})", 
                            (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
            
            cv2.imshow("HDF5 Data Viewer", img_bgr)
            
            # Print joint details to terminal
            joints = np.round(qpos[i][:6], 3)
            print(f"   Step {i+1} | Joints: {joints}")
            
            key = cv2.waitKey(0) & 0xFF
            
            if key == ord('q'):
                print("Exiting...")
                cv2.destroyAllWindows()
                exit()
            elif key == ord('n'):
                break

cv2.destroyAllWindows()
print("✅ Finished viewing all data.")
