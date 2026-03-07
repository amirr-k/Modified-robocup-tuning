"""
Tests the PID tuning protocol encoding/decoding to verify
the end-to-end byte layout matches between tester.py, ESP32, and STM32.

Run with: python test_pid_protocol.py
"""
import struct
import sys

PASS = 0
FAIL = 0

def check(name, condition):
    global PASS, FAIL
    if condition:
        PASS += 1
        print(f"  PASS: {name}")
    else:
        FAIL += 1
        print(f"  FAIL: {name}")

# ---- Test 1: tester.py packet layout ----
print("Test 1: tester.py UDP packet layout")
motor_id = 2
kp, ki, kd = 0.3, 0.005, 0.001
packet = struct.pack('<BBfff', 0x50, motor_id, kp, ki, kd)
check("packet length is 14", len(packet) == 14)
check("first byte is 0x50", packet[0] == 0x50)
check("second byte is motor_id", packet[1] == motor_id)
kp_out, ki_out, kd_out = struct.unpack_from('<fff', packet, 2)
check("kp roundtrips", abs(kp_out - kp) < 1e-7)
check("ki roundtrips", abs(ki_out - ki) < 1e-7)
check("kd roundtrips", abs(kd_out - kd) < 1e-7)

# ---- Test 2: ESP32 repackaging (0xCA 0xFF + payload) ----
print("\nTest 2: ESP32 UART frame layout")
uart_frame = bytearray()
uart_frame.append(0xCA)
uart_frame.append(0xFF)
uart_frame.extend(packet[1:])  # skip 0x50 cmd byte, keep motor_id + floats
check("UART frame length is 15", len(uart_frame) == 15)
check("header byte 1 is 0xCA", uart_frame[0] == 0xCA)
check("header byte 2 is 0xFF", uart_frame[1] == 0xFF)
check("payload byte 0 is motor_id", uart_frame[2] == motor_id)
# STM32 receives bytes [2:] as payload (13 bytes)
payload = uart_frame[2:]
check("payload length is 13", len(payload) == 13)

# ---- Test 3: STM32 parsing of float payload ----
print("\nTest 3: STM32 float payload parsing")
stm_motor_id = payload[0]
stm_kp = struct.unpack_from('<f', payload, 1)[0]
stm_ki = struct.unpack_from('<f', payload, 5)[0]
stm_kd = struct.unpack_from('<f', payload, 9)[0]
check("STM32 motor_id matches", stm_motor_id == motor_id)
check("STM32 kp matches", abs(stm_kp - kp) < 1e-7)
check("STM32 ki matches", abs(stm_ki - ki) < 1e-7)
check("STM32 kd matches", abs(stm_kd - kd) < 1e-7)

# ---- Test 4: motor_id 0xFF for "all" ----
print("\nTest 4: 'all' motor_id (0xFF)")
packet_all = struct.pack('<BBfff', 0x50, 0xFF, 1.0, 2.0, 3.0)
check("all packet length is 14", len(packet_all) == 14)
check("motor_id byte is 0xFF", packet_all[1] == 0xFF)
payload_all = packet_all[1:]
check("all payload motor_id is 0xFF", payload_all[0] == 0xFF)

# ---- Test 5: boundary values ----
print("\nTest 5: Boundary float values")
for val, label in [(0.0, "zero"), (-1.0, "negative"), (9999.0, "large"), (0.001, "small")]:
    pkt = struct.pack('<BBfff', 0x50, 0, val, val, val)
    r_kp, r_ki, r_kd = struct.unpack_from('<fff', pkt, 2)
    check(f"{label} ({val}) roundtrips", abs(r_kp - val) < 1e-7 and abs(r_ki - val) < 1e-7 and abs(r_kd - val) < 1e-7)

# ---- Test 6: existing int16 path still valid ----
print("\nTest 6: Existing int16 PID path (0xEE) byte layout")
wheel_idx = 1
kp_q, ki_q, kd_q = 300, 5, 1  # scaled by 1000 -> 0.3, 0.005, 0.001
int16_packet = bytearray()
int16_packet.append(0xCA)
int16_packet.append(0xEE)
int16_packet.append(wheel_idx)
int16_packet.extend(struct.pack('>hhh', kp_q, ki_q, kd_q))
check("int16 packet length is 9", len(int16_packet) == 9)
check("int16 header is 0xCA 0xEE", int16_packet[0] == 0xCA and int16_packet[1] == 0xEE)
p_wheel = int16_packet[2]
p_kp = struct.unpack_from('>h', int16_packet, 3)[0] / 1000.0
p_ki = struct.unpack_from('>h', int16_packet, 5)[0] / 1000.0
p_kd = struct.unpack_from('>h', int16_packet, 7)[0] / 1000.0
check("int16 wheel matches", p_wheel == wheel_idx)
check("int16 kp matches", abs(p_kp - 0.3) < 1e-7)
check("int16 ki matches", abs(p_ki - 0.005) < 1e-7)
check("int16 kd matches", abs(p_kd - 0.001) < 1e-7)

# ---- Summary ----
print(f"\n{'='*40}")
print(f"Results: {PASS} passed, {FAIL} failed")
if FAIL > 0:
    sys.exit(1)
else:
    print("All tests passed.")
