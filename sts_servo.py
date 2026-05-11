import serial
import time
import struct

class STSServoInterface:
    def __init__(self, port, baudrate=1000000, timeout=0.1):
        self.serial = serial.Serial(port, baudrate, timeout=timeout)
        self.serial.reset_input_buffer()

    def _write_packet(self, id, instruction, params):
        length = len(params) + 2
        checksum = ~(id + length + instruction + sum(params)) & 0xFF
        packet = [0xFF, 0xFF, id, length, instruction] + params + [checksum]
        self.serial.write(bytes(packet))

    def enable_torque(self, id):
        # Instruction 0x03 (WRITE), Address 0x28 (40), Data 1 (Enable)
        self._write_packet(id, 0x03, [0x28, 0x01])

    def disable_torque(self, id):
        # Instruction 0x03 (WRITE), Address 0x28 (40), Data 0 (Disable)
        self._write_packet(id, 0x03, [0x28, 0x00])

    def read_position(self, id):
        # Instruction 0x02 (READ), Address 0x38 (56), Length 2
        self.serial.reset_input_buffer()
        self._write_packet(id, 0x02, [0x38, 0x02])
        
        # Expecting: 0xFF, 0xFF, ID, Length(4), Error, Data_L, Data_H, Checksum
        response = self.serial.read(8)
        if len(response) == 8 and response[0] == 0xFF and response[1] == 0xFF:
            if response[2] == id:
                pos = response[5] | (response[6] << 8)
                if pos > 32767:
                    pos -= 65536 # Handling negative signs if applicable, though STS is 0-4095
                return pos
        return -1

    def sync_write_positions(self, servo_dict, speed=0):
        # servo_dict: {id: position_steps}
        # Instruction 0x83 (SYNC WRITE)
        # Params: Address, DataLength, ID1, Data1_1, Data1_2..., ID2, Data2_1, Data2_2...
        address = 0x2A # Goal Position
        data_length = 4 # Position (2 bytes) + Speed (2 bytes)
        
        params = [address, data_length]
        for id, pos in servo_dict.items():
            pos = int(pos)
            pos_l = pos & 0xFF
            pos_h = (pos >> 8) & 0xFF
            speed_l = speed & 0xFF
            speed_h = (speed >> 8) & 0xFF
            params.extend([id, pos_l, pos_h, speed_l, speed_h])
            
        # ID for sync write is broadcast (0xFE)
        self._write_packet(0xFE, 0x83, params)
        
    def close(self):
        if self.serial and self.serial.is_open:
            self.serial.close()
            
    def reset_input_buffer(self):
        if self.serial and self.serial.is_open:
            self.serial.reset_input_buffer()
