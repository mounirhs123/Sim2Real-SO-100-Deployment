# SO-ARM101 Pick Policy (Sim2Real)

## Overview
This folder contains the certified `.onnx` Neural Network policy for purely picking and lifting the cube (`model_16598` from `2026-04-11`). It achieves expert-level performance in simulation for approaching, squeezing, and lifting a 4cm cube located randomly on the table.

## The Model
- **File**: `policy.onnx`
- **Framework**: ONNX Runtime (compatible with Rust `ort` crate, C++, and Python)

### 1. Model Inputs (Observations)
The model expects a 1D tensor of length `28`. You must construct this array at every timestep (e.g. 50Hz) and feed it to the model.

**Observation Vector Breakdown [Size: 28]:**
1.  `[0..6]`: **Joint Positions** (Current angles of the 6 motors, normalized/scaled)
2.  `[6..12]`: **Joint Velocities** (Current speeds of the 6 motors)
3.  `[12..18]`: **Previous Actions** (The 6 target joints requested in the *previous* timestep)
4.  `[18..25]`: **Target Object Pose** (X, Y, Z, Qw, Qx, Qy, Qz of the cube)
5.  `[25..28]`: **End-Effector Pose** (X, Y, Z of the gripper's tooltip)

*(Note: Depending on how the normalizers are configured, ensure that input angles match the simulated limits of the SO-ARM100).*

### 2. Model Outputs (Actions)
The model outputs a 1D tensor of length `6`.
-   `[0..6]`: **Joint Position Targets** for the next timestep. 

**Critical Hardware Safety Note:** 
The outputs are *deltas* (actions), which are scaled and added to the default joint positions inside the environment. You must apply the same `action_scale` (from `sim2real_env_cfg.py`) and pass these targets through your physical PD controller smoothly to avoid violent jerks on startup.

## Running in Rust
To load and run this in your `QVisionSystem` high-performance Rust backend:

```rust
use ort::{GraphOptimizationLevel, Session, Value};
use ndarray::Array1;

fn execute_policy(obs: Array1<f32>) -> ort::Result<Array1<f32>> {
    let session = Session::builder()?
        .with_optimization_level(GraphOptimizationLevel::Level3)?
        .commit_from_file("policy.onnx")?;
        
    // Convert your 28-dim observation array to a tensor shape [1, 28]
    let input_tensor = Value::from_array(obs.into_shape((1, 28)).unwrap())?;
    
    // Run Inference
    let outputs = session.run(ort::inputs!["obs" => input_tensor]?)?;
    let actions: ort::tensor::OrtOwnedTensor<f32, _> = outputs["actions"].try_extract()?;
    
    // Returns the 6 action targets
    Ok(actions.view().to_owned().into_shape(6).unwrap())
}
```
