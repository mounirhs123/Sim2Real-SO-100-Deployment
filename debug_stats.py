import pickle
import numpy as np

stats_path = r"C:\Users\123hm\Downloads\ACT-main\ACT-main\checkpoints\so100_pick\dataset_stats.pkl"
with open(stats_path, 'rb') as f:
    stats = pickle.load(f)

print("QPOS Mean:", stats['qpos_mean'])
print("QPOS Std:", stats['qpos_std'])
