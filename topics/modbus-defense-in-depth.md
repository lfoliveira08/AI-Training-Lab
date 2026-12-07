# Modbus TCP Defense in Depth: Is Segmentation Enough?

## One-sentence idea
Segmentation changes who can reach port 502. It does not change what Modbus trusts: any host that can reach the port can read and write. So the hosts that are still allowed, such as the Level 2 HMI, become the whole attack surface, and you need controls that work after the firewall has said "allow".

## Intuition
Segmentation is a locked door on the control room. Modbus is the whiteboard inside, which anyone in the room can erase. The lock keeps strangers out. It does nothing about a person who is already inside, or someone who has taken over the operator's chair, and it does not tell you afterwards who changed the numbers.

## What the references state (verbatim claims only)

| Claim | Source |
|---|---|
| Modbus has no authentication or encryption. | references/markdown/sample-modbus-basics.md, section 4 |
| Any host that can reach port 502 can read and write registers. | references/markdown/sample-modbus-basics.md, section 4 |
| Therefore Modbus "must be isolated on a segmented network". | references/markdown/sample-modbus-basics.md, section 4 |
| Purpose of OT segmentation: separate control networks from corporate IT. | references/pdfs/sample-ot-segmentation.pdf, item 1 |
| Purdue levels: L0 field devices, L1 PLCs, L2 HMI/SCADA, L3 operations, L4-5 enterprise. Traffic crosses levels only through a DMZ. | references/pdfs/sample-ot-segmentation.pdf, item 2 |
| Controls: firewalls with allow-lists, one-way gateways, no direct internet access. | references/pdfs/sample-ot-segmentation.pdf, item 3 |
| Modbus TCP on port 502 should be reachable only from the Level 2 HMI. | references/pdfs/sample-ot-segmentation.pdf, item 4 |

Write functions 0x05, 0x06 and 0x10 change device state (sample-modbus-basics.md, section 3). See topics/modbus-tcp-basics.md.

## Where the sources agree
1. Both treat network reachability as the main control. The Markdown file says Modbus must be isolated. The PDF says how: limit port 502 to the L2 HMI.
2. Both frame the threat as coming from outside the allowed zone, either a random host (Markdown) or IT and internet traffic (PDF items 1 and 3).
3. Neither source says segmentation is sufficient. Neither says it is insufficient either. Each presents it as the only control it lists. That silence is the gap this note looks at.

## Tensions and ambiguities inside the references
- **"Only through a DMZ" vs. "reachable from the L2 HMI".** Read literally, PDF item 2 says every level crossing goes through a DMZ, including L2 to L1. Item 4 allows the HMI to reach PLCs directly on port 502. The usual reading (my inference) is that the DMZ sits at the IT/OT boundary, often called "Level 3.5", and L2 to L1 traffic passes through a firewall, not a DMZ. The PDF does not clarify this.
- **One-way gateways vs. HMI writes.** A one-way gateway (data diode) cannot carry Modbus request and response traffic, and an HMI must write setpoints. So the gateways in item 3 can only belong at the OT-to-IT boundary, for example to send historian data upward. They cannot protect the HMI-to-PLC path. This is my inference; the PDF does not say where they go.
- **The Markdown file's own logic undercuts sufficiency.** "Any host that can reach port 502 can read and write." After segmentation, the HMI is such a host. So by the reference's own statement, whoever controls the HMI controls every register on every reachable PLC.

## What the references leave out (my analysis, not stated in the sources)

| Gap | Why segmentation does not cover it |
|---|---|
| **Compromise of the allowed HMI** (malware, phishing via a dual-homed workstation, poisoned project file) | The firewall checks source IP and port. The attacker's traffic comes from the HMI's IP to port 502, so it matches the allow rule exactly. |
| **Insider threat** (operator, contractor, engineer) | They are legitimately at the HMI. Modbus has no user identity, so the PLC cannot tell an approved change from a malicious one. |
| **No authorization** | Every client may use every function code on every register. An HMI that should only read tank levels can still send 0x10 to a safety interlock register. |
| **No integrity or encryption** | Anyone who can get on-path inside L1/L2 (ARP spoofing, rogue switch port, SPAN misuse) can read or change frames. TCP checksums catch accidents, not attackers. |
| **Lateral and other paths** | Engineering workstations, PLC-to-PLC traffic, L1-L0 links, vendor remote access, wireless, serial-to-TCP gateways and USB media are not covered by either source. |
| **Detection and audit** | Neither source mentions logging or monitoring. Even if segmentation works, nobody would see a bad write when it happens. |
| **Misconfiguration and drift** | Allow-lists fail when a temporary "any to any" rule is forgotten. Nothing in the sources checks for this. |
| **Physical consequence limits** | Nothing stops a well-formed write with a dangerous value. |

## Lab check (run 2026-12-07, pure Python, no device)
I built Modbus TCP frames from the MBAP layout in sample-modbus-basics.md section 2 and passed them through two toy filters:
- **L3/L4 allow-list:** source IP = HMI and destination port = 502. This is the PDF's control.
- **DPI policy:** the HMI may use 0x03 on registers 0-199 and 0x06 on registers 100-109 only.

```
legit                  bytes=0001000000060106006902ee L4=True DPI=True
malware-in-range       bytes=00020000000601060069270f L4=True DPI=True
malware-out-of-range   bytes=000300000006010600280000 L4=True DPI=False
```

What this shows:
- The allow-list passes all three frames, including both malicious ones, because they come from the trusted HMI.
- Function-code and register filtering blocks the write outside the allowed range, but passes a write in range with an absurd value (9999).
- So each layer narrows the attack. Value checks need process knowledge: limits in the PLC logic, or a separate safety instrumented system.

The frame bytes match the reference layout: transaction ID, protocol ID 0, length 6, unit ID 1, then the function code, address and value. The filters are a simulation of the idea, not a real product.

## Additional controls needed (inference and general knowledge, not in the references)
Grouped by the gap each one closes:
1. **Protect the allowed host:** harden and allow-list applications on the HMI, no email or web on it, patching, removable-media control, MFA for HMI and remote logins.
2. **Add authorization on the wire:** Modbus-aware firewalls or DPI that filter by function code, unit ID and register range for each source. Make historians and other observers read-only.
3. **Restrict writes at the device:** use the PLC's run/program key switch, write-protect registers in PLC logic, and range-check setpoints in ladder logic.
4. **Integrity and authentication:** Modbus/TCP Security (TLS with X.509 certificates and role-based authorization, port 802; general knowledge, check against the spec), or tunnels such as IPsec or a VPN where the devices do not support it. Use port security and 802.1X against rogue on-path hosts.
5. **Detection:** passive OT monitoring or an IDS that alerts on new talkers to port 502, writes outside maintenance windows, unexpected function codes (for example 0x08 diagnostics or 0x2B device identification scans), and value anomalies. Centralize HMI and firewall logs.
6. **Physical and safety layer:** an independent safety instrumented system and hardwired interlocks, so that even a fully authorized malicious write cannot exceed safe limits.
7. **Process and people:** two-person rule or change management for setpoint and logic changes, least privilege for operator roles, insider-threat procedures, and regular firewall rule reviews.
8. **Recovery:** offline backups of PLC programs and configurations, and a tested incident response plan.

These map to defense-in-depth frameworks such as IEC 62443 zones and conduits and the NIST SP 800-82 guidance. Those are not in references/; add them before relying on specific clauses.

## Verdict
- **Stated by the references:** segmentation, plus allowing port 502 only from the L2 HMI, is the control they prescribe. They do not discuss whether it is sufficient.
- **My conclusion (high confidence in the reasoning):** no. Segmentation is necessary but not sufficient. It reduces the set of hosts that can attack to the trusted ones. Modbus's lack of authentication, authorization and integrity means that compromising or misusing one of those hosts gives full read and write control, and nothing in the referenced design would detect it.

## Common misconceptions
- **"If only the HMI can reach the PLC, the PLC is safe."** The PLC is exactly as safe as the HMI and everyone who can sit at it.
- **"Firewall allow-lists equal authorization."** An IP and port rule identifies a machine, not a user or an action. Without DPI it cannot tell a read from a write.
- **"A data diode protects Modbus."** It can only protect data flowing one way, for example up to IT. The interactive HMI-to-PLC Modbus path cannot use one.
- **"TCP checksums give integrity."** They detect noise. An attacker who changes a frame simply recomputes them.
- **"Encryption fixes Modbus."** TLS alone protects the wire. Without role-based authorization, a compromised authenticated HMI can still write anything.
- **"Segmentation is a one-time project."** Rules drift, and temporary exceptions become permanent unless rules are reviewed.

## Key terms
Purdue model, DMZ / Level 3.5, allow-list, one-way gateway (data diode), deep packet inspection, function-code filtering, Modbus/TCP Security, safety instrumented system, insider threat, lateral movement.

## Open questions
- Add IEC 62443-3-3 or NIST SP 800-82 to references/ to support the "additional controls" section with citations.
- Does the lab's OpenPLC setup support register write protection or Modbus/TCP Security?

## Integrity proof sketch
*Added 2026-12-07. Everything in this section is my own formal reasoning, except the two premises marked [ref]. Details of Modbus/TCP Security are unverified general knowledge.*

**Premises.**
- (P1) [ref] Modbus has no authentication or encryption (references/markdown/sample-modbus-basics.md, section 4).
- (P2) [ref] The only access control is a firewall allow-list: port 502 is reachable only from the L2 HMI (references/pdfs/sample-ot-segmentation.pdf, items 3 and 4).
- (P3) [inference] The PLC's accept function is `Acc(src, dport, m) = [src = IP_HMI and dport = 502]`. It depends only on public header fields and uses no secret. The TCP checksum, sequence numbers and the MBAP transaction ID are all computable from what is observed on the wire, so they add no secret.
- Threat model: a Dolev-Yao adversary A that is on-path inside the allowed segment (ARP spoofing, rogue switch port). A can read, drop, inject and modify frames, and can set any header field, including the source IP.

**Game 1: existential forgery (INT-CTXT style).** The HMI sends m_1..m_q, which A observes. A wins if the PLC accepts some m* that is not in {m_i}.
A's strategy: take m_1 = (HMI -> PLC:502, 0x06, reg 105, value 750) and rewrite the value to 9999. Fix the TCP sequence number and checksum, which are public. By (P3), Acc reads only src and dport, and those are unchanged, so Acc = 1. Pr[win] = 1, with one query and constant work. No assumption about A's computing power is needed. That makes this an information-theoretic break, not just a computational one.

**Game 2: replay.** A wins if the PLC accepts a message more times than the HMI sent it. A resends m_1 later, for example an "open valve" command after the operator has closed it. Acc is stateless, so Pr[win] = 1. Any stateless verifier is open to this, even one with a perfect MAC.

**Why the allow-list cannot be patched into a fix.** A verifier wins Game 1 only if the adversary cannot compute something the honest sender can compute. That requires a secret K held by the HMI and the PLC and not by A. An IP address is an identifier, not a secret: A sees it on every frame. So *any* rule that uses only header fields, including DPI on function code and register, loses Game 1 against an on-path adversary. DPI shrinks the set of messages A can usefully forge. It does not change the win probability for messages inside that set.

**Minimal primitives (derived).**
1. **A MAC that is EUF-CMA secure**, keyed with K and computed over the *whole* application data unit (MBAP header and PDU). It must cover the whole frame: a MAC over the PDU alone lets A swap unit IDs or transaction IDs. Reduction: any A that wins Game 1 against the MAC-protected channel with probability e directly gives a MAC forger with advantage e. Encryption is not needed for integrity. If confidentiality is also wanted, use AEAD, which provides both.
2. **Freshness:** a monotonic counter or sequence number inside the MAC input, plus receiver state (last accepted value, or a sliding window). Alternatives are a challenge nonce from the PLC, or a timestamp with a window, which needs synchronized clocks. This defeats Game 2. Include a direction or role label so that a response cannot be reflected back as a request.
3. **Key establishment:** K must be shared by the HMI and the PLC only, and must be fresh for each session, so that counters can restart without reusing (K, ctr) pairs. Options: pre-shared keys (simple, but hard to manage across many PLCs, and one leak breaks every session), or authenticated key exchange (for example ECDHE signed with certificates). The authentication is required: an *unauthenticated* Diffie-Hellman exchange loses to the same on-path A by man-in-the-middle, which brings Game 1 back. Ephemeral DH adds forward secrecy.

The toy lab (scratch script, pure Python) confirmed the expected outcomes. The allow-list accepted both the forged frame (value 9999) and the replayed frame. HMAC-SHA256 over (counter || frame) with a receiver counter check accepted the genuine frame and rejected both the forgery and the replay. MAC verification without the counter check accepted the replay.

**Mapping to real protocols (general knowledge, unverified, not in references/).** As I understand it, Modbus/TCP Security wraps Modbus in TLS (mutual X.509 authentication, often on port 802). TLS supplies all three primitives: an authenticated handshake for key establishment, AEAD or HMAC for the MAC, and implicit record sequence numbers for freshness within a connection. Two caveats. First, TLS does not stop replay of a whole *application-level* command across separate sessions unless the application also checks state. Second, TLS authenticates the HMI endpoint. If the HMI itself is compromised, the attacker holds K, which is the residual risk covered in the Verdict above. IPsec AH or ESP with anti-replay windows is the tunnel-based equivalent.

**Misconceptions specific to this proof.**
- "A MAC alone gives integrity." It stops forgery (Game 1) but not replay (Game 2).
- "Encrypting without authentication is enough." Malleable modes such as CTR mode or stream ciphers let A flip value bits without knowing the plaintext.
- "Diffie-Hellman solves key distribution." Only authenticated DH does. Plain DH just moves the man-in-the-middle into the handshake.
- "Port security or 802.1X provides message integrity." It makes it harder to *become* on-path. It gives no cryptographic guarantee once someone is on-path.

## Check question
An attacker has fully compromised the L2 HMI. Your plant has a Modbus-aware DPI firewall that allows that HMI to use 0x06 only on setpoint registers 100-109, and Modbus/TCP Security with TLS and a valid HMI certificate. The attacker writes a dangerous but in-range value to register 105. Which of the controls in this note would block or detect this write, which would let it through, and why? Then name the single layer you would add if you could add only one, and justify it against the cost of false positives that would stop legitimate operator changes.
