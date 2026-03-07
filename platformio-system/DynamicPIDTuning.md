### Dynamic PID Tuning (ESP32 → STM32)

This project supports **live PID gain tuning** over Wi‑Fi, without reflashing either the ESP32 or STM32. The flow is:

- PC sends a **binary PID tuning datagram** over UDP to the ESP32
- ESP32 forwards a compact **UART PID frame** to the STM32
- STM32 updates the wheel PID gains in RAM and immediately uses them in the control loop

---

### 1. Data path and formats

#### 1.1 UDP packet from PC → ESP32

- **Destination**: same as normal commands
  - IP: `239.42.42.42` (multicast)
  - Port: `11000`
- **Binary format (14 bytes)**:

```text
[0x50][motor_id][kp float][ki float][kd float]
```

- `0x50`            — PID tuning opcode
- `motor_id`       — `0–3` for individual wheels, `0xFF` for “all wheels”
- `kp`, `ki`, `kd` — 32‑bit IEEE754 floats, **little‑endian**

If the ESP32 sees a UDP packet with:

- length `== 14`, and
- first byte `== 0x50`,

it treats it as a PID tuning packet and **does not** run the normal text parser on it.

#### 1.2 UART frame ESP32 → STM32

For a tuning packet, the ESP32 constructs a 15‑byte UART frame:

```text
[0xCA][0xFF][motor_id][kp float][ki float][kd float]
```

- `0xCA`  — UART header byte 1 (shared with motor commands)
- `0xFF`  — UART header byte 2 for **PID tuning** (distinct from `0xFE` for motor commands)

On the STM32 side:

- `[0xCA][0xFE]` → motor command frame (existing format)
- `[0xCA][0xFF]` → PID tuning frame:
  - `motor_id = 0xFF` → apply to all 4 wheel controllers
  - `0 ≤ motor_id ≤ 3` → apply to a single wheel index

The STM32 parses the floats and updates the in‑memory `PID_Gains` for the selected controllers; subsequent control loop iterations immediately use the new gains.

---

### 2. Using the Python tester

There is a small CLI helper at `testing/tester.py` that now supports both **motion commands** and **PID tuning**.

From the `robocup-embedded-platformio` directory:

```bash
python3 testing/tester.py
```

Available commands:

- `t <angle>`       — turn at `<angle>` degrees/second
- `d <speed> <dir>` — dash with `<speed>` in direction `<dir>` degrees
- `s <power>`       — skick (dribbler pulse; power is currently ignored by STM32)
- `k`               — kick
- `c`               — catch
- `stop`            — emergency stop
- `p <motor> <kp> <ki> <kd>` — **set PID gains**

#### 2.1 PID examples

- Tune **front‑right wheel only** (motor index 0):

```text
p 0 0.30 0.00 0.00
```

- Tune **all wheels at once**:

```text
p all 0.25 0.01 0.00
```

Behavior:

- `tester.py` packs the command as `<BBfff` with opcode `0x50` and sends it to `239.42.42.42:11000`.
- ESP32 detects the `0x50` packet and forwards a `[0xCA][0xFF]...` frame over UART.
- STM32 updates the gains in RAM for the chosen motor(s).

---

### 3. Safety and notes

- **No flash writes**: gains are kept in RAM; a power cycle or reset restores the compiled defaults (`MOTORx_GAINS`).
- **Per‑wheel independence**: tuning a single wheel (`p 2 ...`) only affects that wheel’s PID controller.
- **Endianness**: floats must be sent little‑endian; `testing/tester.py` handles this for you.
- **Coexistence with normal commands**: motion commands and PID tuning packets share the same multicast channel; tuning packets are detected by the `0x50` opcode and bypass the text command parser.

