import h5py
import numpy as np
import os

def inspect_episode(file_path):
    print(f"\nInspecting: {file_path}")
    with h5py.File(file_path, 'r') as root:
        print(f"Attributes: {dict(root.attrs)}")
        
        def print_structure(name, obj):
            if isinstance(obj, h5py.Dataset):
                print(f"  Dataset: {name}, Shape: {obj.shape}, Dtype: {obj.dtype}")
        
        root.visititems(print_structure)
        
        # Check some data
        qpos = root['observations/qpos'][:]
        print(f"\nSample qpos (first 3 steps):\n{qpos[:3]}")
        
        action = root['action'][:]
        print(f"\nSample action (first 3 steps):\n{action[:3]}")
        
        if 'observations/images/front' in root:
            images = root['observations/images/front']
            print(f"\nImages shape: {images.shape}")
            # Check if images are empty or zero
            first_frame = images[0]
            print(f"First frame mean: {np.mean(first_frame):.2f}")

if __name__ == "__main__":
    data_dir = r"c:\Users\123hm\Downloads\Sim2Real_Delivery\data\so100_pick"
    episodes = [f for f in os.listdir(data_dir) if f.endswith('.hdf5')]
    
    if not episodes:
        print("No episodes found!")
    else:
        # Inspect first and last episode
        inspect_episode(os.path.join(data_dir, episodes[0]))
        if len(episodes) > 1:
            inspect_episode(os.path.join(data_dir, episodes[-1]))
