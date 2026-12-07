# Purdue model levels

## Summary

The Purdue model layers an industrial (OT) environment from field devices up to enterprise IT. The sample source lists Levels 0-5: Level 0 field devices, Level 1 PLCs, Level 2 HMI/SCADA, Level 3 operations, and Levels 4-5 enterprise. Traffic crosses between levels only through a DMZ, and the goal is to keep control networks separate from corporate IT networks (sample-ot-segmentation.md, items 1-2).

## Levels (per the reference)

- Level 0: field devices (sensors, actuators)
- Level 1: PLCs (controllers)
- Level 2: HMI / SCADA (operator interfaces and supervisory control)
- Level 3: operations
- Levels 4-5: enterprise

## Key terms

- Purdue model (levels 0-5)
- OT (operational technology) network segmentation
- DMZ (the only crossing point between levels)
- PLC, HMI, SCADA
- Firewall allow-list
- One-way gateway
- Modbus TCP, port 502

## Citations

- `references/markdown/sample-ot-segmentation.md`, item 2 (Purdue model levels, DMZ crossing). Item 1 gives the purpose (separate OT from IT). Item 3 covers controls (allow-lists, one-way gateways). Item 4 covers Modbus TCP port 502 reachable only from the Level 2 HMI.
- `references/markdown/sample-ot-segmentation.index.md`, "Per-section summary" item 2 and "Key terms" (same content, single page).
- `references/INDEX.md`, line 5 (source PDF `references/pdfs/sample-ot-segmentation.pdf`, ingested 2026-12-07).

## General knowledge (not in references)

- The Purdue model comes from the Purdue Enterprise Reference Architecture (PERA), developed in the 1990s. Level 3.5 is commonly called the industrial DMZ (IDMZ), and Level 4 usually covers business/ERP systems and Level 5 enterprise/cloud networks. The reference does not mention Level 3.5 or split Levels 4 and 5, so treat these details as general knowledge.

## Open questions

- The reference does not say where the DMZ sits in the level stack (for example, between Level 3 and Level 4). The general-knowledge note above suggests Level 3.5, but this is unconfirmed for this source.
- "Level 3 operations" is brief. The reference does not name the systems at that level.
- The source author and origin are not stated (sample-ot-segmentation.index.md, line 4), so its authority is unverified.
- The reference does not say whether Levels 4 and 5 need separate controls.

## Check for understanding

Why should Modbus TCP on port 502 be reachable only from the Level 2 HMI, and what would a Level 4 business system need to go through to read that data?

## Confidence

High for the level list and the DMZ crossing rule (both stated directly in the reference). Medium for the open-question context. Low for the general-knowledge notes, which are not from the references.
