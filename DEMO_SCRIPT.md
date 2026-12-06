# SiteGuard — 4.5-Minute Demo Video Script

## 0:00 – 0:45 | The Problem
- Show Slide 1–2 briefly.
- Explain: "Amber knows every PO and drawing, but she can't see the job site. On a 20MW data center build, a chiller bolted on the wrong floor or a 2-crate shortage signed off at the gate costs weeks."

## 0:45 – 1:15 | Architecture & MCP Setup
- Show terminal running `python -m pytest -v` (11/11 passing).
- Start the Field Console: `uvicorn siteguard.web_app:app --port 8000` and open `http://localhost:8000`.
- Point out `src/siteguard/mcp_server.py` showing the 4 `@mcp.tool()` endpoints Amber calls directly.

## 1:15 – 2:15 | Live Demo 1 & 2: Wrong-Floor Chiller + Gate Shortage
- Click **"1. Chiller Wrong Floor"**:
  - Show `chiller_wrong_floor.png` scanned at Floor 3, Room 301.
  - Point out `FAIL_MISMATCH` banner, `97%` confidence, and exact citations (`PO-2026-101 line 1` and `DWG-MEP-04 Floor 4 Room 402`).
- Click **"3. Gate Delivery Shortage"**:
  - Show `gate_delivery_short.png` (8 crates visible vs. 10 ordered).
  - Point out `FAIL_SHORTAGE` and `HOLD-QUARANTINE` action.

## 2:15 – 3:15 | Live Demo 3 & 4: Site-Walk Clash + Human Handoff
- Click **"5. Site-Walk Clash"**:
  - Show verbal transcript moving `EATON-PNL-480V-B` to Room 302.
  - Point out `FAIL_CLASH` citing `SCH-302 row 18` (480V feeder not ready until Dec 20).
- Click **"4. Blurry Tag (Ask Human)"**:
  - Show `blurry_unreadable_tag.png`.
  - Point out `HUMAN_REVIEW_REQUIRED` (`needs_human_review: true`)—SiteGuard refuses to guess!

## 3:15 – 4:15 | Live Demo 5: Warehouse Locator & Raw MCP JSON
- Click **"6. Warehouse Route"** to show `HOLD-QUARANTINE-GATE-B` → `Floor 2, Room 204`.
- Scroll to the **Raw Structured JSON** panel to show the exact payload Amber receives via MCP.

## 4:15 – 4:30 | Wrap-Up
- Summarize: Zero hallucination, synthetic privacy IDs, works on unseen data, ready for Amber in Round 2.
