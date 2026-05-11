# Sim2Real SO-100 Deployment

This repository provides the hardware deployment layer for the **SO-100 robotic arm** (6-axis). It handles direct communication with the **STS3215 Smart Serial Servos**, sensor feedback calibration, and manual teleoperation for data collection.

## Key Features
- **Direct STS Control**: High-speed (1M baud) serial interface for low-latency movement.
- **Advanced Teleoperation**: Multi-joint keyboard control supporting simultaneous movement.
- **Sim-to-Real Calibration**: Utility scripts to find motor ranges and apply hardware offsets.
- **Unified Interface**: `Sim2RealController` for easy integration with high-level AI policies.

## Project Structure
```text
├── sts_servo.py            # Low-level STS3215 protocol implementation
├── sim2real_deploy.py      # Main menu: Calibration, Inference, and Manual Control
├── manual_keyboard_control.py # Multi-key teleoperation using pynput
├── record_keyboard_teleop.py  # Demonstration recording pipeline
├── hardware_config.json    # Joint limits, offsets, and port settings
├── sim2real_firmware.ino   # ESP32 firmware for bridge mode
└── auto_sweep_joints.py    # Diagnostic script for hardware testing
```

## Installation

1. **Hardware**: Connect your ESP32 to the STS3215 servo chain and ensure a 6V-12V power supply is connected.
2. **Environment**:
   ```bash
   conda create --name sim2real python=3.9
   conda activate sim2real
   pip install pyserial numpy pynput
   ```
3. **Firmware**: Upload `sim2real_firmware.ino` to the ESP32.

## Usage

### 1. Hardware Calibration
Find the physical limits of your arm to update `hardware_config.json`:
```bash
python sim2real_deploy.py
# Select Option 1 (Calibration Mode)
```

### 2. Manual Keyboard Control
Move the arm using your keyboard. This supports holding multiple keys to move multiple joints at once:
```bash
python manual_keyboard_control.py
```
**Controls**:
- **A / D**: Base
- **W / S**: Shoulder
- **R / F**: Elbow
- **Up / Down**: Wrist Pitch
- **Left / Right**: Wrist Roll
- **Q / E**: Gripper

### 3. Record Demonstrations
Record trajectories for imitation learning (ACT):
```bash
python record_keyboard_teleop.py --task pick_cube
```

### 4. Deploy Policy (Inference)
Run a trained model or a coordinate-based target movement:
```bash
python sim2real_deploy.py
# Select Option 2 (Inference Mode)
```

## Troubleshooting
- **Serial Timeout**: Ensure the `com_port` in `hardware_config.json` matches your device.
- **Invalid Readings (-9.99)**: Check the servo power and daisy-chain connections.
- **Jerky Movement**: Verify the `baud_rate` (1,000,000 for direct, 115,200 for ESP32 bridge).
