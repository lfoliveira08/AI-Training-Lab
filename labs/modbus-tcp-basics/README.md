# Lab: Modbus TCP by Hand (and why it is insecure)

Time: about 30 minutes. Python 3 standard library only. Localhost only.

## Before you start
Read `labs/TUTORIAL.md` (a three-minute guide to the system). On the website, the lab page shows it step by step and unlocks the lab afterwards.

## Goal
Build Modbus TCP request frames yourself with `struct` (MBAP header plus function code 0x03 and 0x06), send them to a simulated server on `127.0.0.1:5020`, and see for yourself that the server accepts a write from any client with no authentication.

## Prerequisites
- Python 3.8+ (no pip installs).
- Two terminals.
- Read `topics/modbus-tcp-basics.md` first.

## Source references
- `references/markdown/sample-modbus-basics.md`: section 2 (MBAP header), section 3 (function codes), section 4 (no authentication or encryption).
- `topics/modbus-tcp-basics.md`.
- Not in your references (general knowledge, verify): exception replies set the high bit of the function code, e.g. 0x85.

## Safety
`server.py` binds only to 127.0.0.1 on port 5020 (not 502). It is a toy. Do not point your client code at any device or network you do not own.

## Files
- `server.py`: simulated server (10 holding registers; supports 0x03 and 0x06). Do not edit.
- `starter.py`: your work, with TODOs.
- `solution/`: reference answer. Do not peek until you have tried.

## Steps
1. Terminal 1: `python server.py`. You should see `simulated Modbus TCP on 127.0.0.1:5020`. Leave it running.
2. Open `starter.py`. Frame layout, all big-endian:
   - MBAP (7 bytes): transaction ID (2), protocol ID = 0 (2), length (2), unit ID (1)
   - PDU: function code (1) + data
   - `length` counts the unit ID byte plus the PDU.
3. TODO 1: implement `build_mbap` with `struct.pack(">HHHB", ...)`.
4. TODO 2: implement `build_read_holding` (0x03: start address, quantity).
5. TODO 3: implement `build_write_single` (0x06: register address, value).
6. TODO 4: implement `parse_read_response`, including detecting an exception (high bit set on the function byte).
7. Terminal 2: `python starter.py`. Confirm the first read prints three register values.
8. TODO 5 and 6: write 9999 to register 0, then read it back. Watch Terminal 1: the server logs the client address and the write.
9. TODO 7: send an unsupported function code and decode the exception reply.
10. Think about it: what in your code proved who you are? (Nothing.)

## Expected result
```
registers before: [100, 250, 0]
write response:   ... 06 00 00 27 0f      (echo of your request)
registers after:  [9999, 250, 0]
exception response: 00 04 00 00 00 03 01 85 01
```
The server console shows lines such as `WRITE addr=0 100 -> 9999  (no auth check!)`. Restart `server.py` to reset the registers.

## How to know you're done
- Your frames, printed as hex, match the byte layout above (check length = PDU bytes + 1).
- The register value changed from 100 to 9999 using only a TCP connection.
- You can explain in one or two sentences why segmentation and firewalls are the defense, not the protocol.

## Stretch goals
- Use a different unit ID and a different source port; confirm the server still accepts you.
- Write a tiny "allow-list" wrapper in the server that rejects writes from unknown client addresses. Does that count as authentication? (Hint: addresses can be spoofed on a flat network.)
- Make the client log every request it sends, then think about how an IDS could flag 0x06 from an unknown host.
- Add function 0x10 (Write Multiple Registers) to your client and to the server.

## Solution
Only after trying: `solution/solution.py` (run with the server up).
