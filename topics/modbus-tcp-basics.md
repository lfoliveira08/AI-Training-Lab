# Modbus TCP Basics: Function Codes and Why Modbus Is Insecure

## One-sentence idea
Modbus TCP is a simple request/response protocol where a client sends a function code (what to do) plus data over TCP port 502, and the server does it, with no check on who is asking.

## Intuition
Think of a shared whiteboard in an open room. Anyone who walks in can read any number or erase and rewrite it. The function code is the verb ("read this", "write that"). Nothing asks "who are you?".

## Precise explanation

### Roles and framing (from your references)
- The client (master) opens a TCP connection to a server (slave), usually on port 502, and sends request frames. [references/markdown/sample-modbus-basics.md, section 1]
- A frame is an MBAP header (transaction ID, protocol ID = 0, length, unit ID) followed by a function code and data. [same file, section 2]

### Function codes (from your references)
| Code | Name | Effect |
|------|------|--------|
| 0x01 | Read Coils | Read on/off outputs (read-only) |
| 0x03 | Read Holding Registers | Read 16-bit values (read-only) |
| 0x05 | Write Single Coil | Set one on/off output (changes state) |
| 0x06 | Write Single Register | Set one 16-bit value (changes state) |
| 0x10 | Write Multiple Registers | Set a block of registers (changes state) |

Source: [references/markdown/sample-modbus-basics.md, section 3]. Reads are reconnaissance; writes change the physical process.

### Why it is insecure
The reference states that Modbus has no authentication or encryption, so any host that can reach port 502 can read and write registers. It therefore must be isolated on a segmented network. [same file, section 4]

Consequences (reasoning from that statement plus general knowledge, see below):
- No authentication: the server cannot tell a legitimate HMI from an attacker.
- No authorization: every client may use every function code, including writes.
- No encryption: values and commands are visible on the wire to anyone who can sniff.
- No integrity check beyond TCP: a man-in-the-middle can alter requests or replies.

## Concrete example
An attacker on the same flat network connects to a PLC at port 502 and sends function code 0x06 (Write Single Register) to a setpoint register, for example changing a tank-level limit. The PLC accepts it because the frame is well-formed. Defense is network-level: segmentation, firewalls and allow-lists, since the protocol itself offers none.

## From your references vs. general knowledge
- From your references: port 502, MBAP header fields, the five function codes listed, no authentication or encryption, need for segmentation.
- General knowledge (not in your references, verify before relying on it): Modbus has more function codes (e.g. 0x02, 0x04, 0x0F, 0x16, 0x17) and exception responses set the high bit of the function code (e.g. 0x83); a secured variant, Modbus/TCP Security, wraps Modbus in TLS on port 802. Add a reference file to confirm.

## Key terms
MBAP header, unit ID, function code, coil, holding register, client/server (master/slave), segmentation.

## Open questions
- How would an IDS detect unexpected write function codes (0x05/0x06/0x10) from unknown hosts?
- Does the lab's OpenPLC setup use unit IDs for gateways, and what do they imply for access?
- Add a fuller Modbus specification to references/ to cover the remaining function codes.
