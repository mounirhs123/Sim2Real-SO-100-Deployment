import h5py
import os
import numpy as np

data_dir = r"c:\Users\123hm\Downloads\Sim2Real_Delivery\data\so100_pick"
episodes = [f for f in os.listdir(data_dir) if f.endswith('.hdf5')]
print(f"Total episodes found: {len(episodes)}")

issues = []
for ep in episodes:
    file_path = os.path.join(data_dir, ep)
    try:
        with h5py.File(file_path, 'r') as root:
            qpos = root['observations/qpos']
            images = root['observations/images/front']
            action = root['action']
            
            if qpos.shape != (12, 8):
                issues.append(f"{ep}: Invalid qpos shape {qpos.shape}")
            if images.shape != (12, 480, 640, 3):
                issues.append(f"{ep}: Invalid images shape {images.shape}")
            if action.shape != (12, 8):
                issues.append(f"{ep}: Invalid action shape {action.shape}")
                
            # Check for non-zero data in qpos
            if np.all(qpos[:] == 0):
                issues.append(f"{ep}: qpos is all zeros")
                
    except Exception as e:
        issues.append(f"{ep}: Error reading file - {str(e)}")

if not issues:
    print("All 50 episodes are VALID and consistent!")
else:
    print(f"Found issues in {len(issues)} files:")
    for issue in issues[:10]: # Show first 10
        print(f"  - {issue}")
