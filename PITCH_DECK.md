# SiteGuard — Pitch Deck (9 Slides)

## Slide 1: Title
- **SiteGuard: Contextual Intelligence for Amber**
- Track 02 — Contextual Intelligence | Kaya AI Grand Challenge (Edition 2)
- *Stopping million-dollar job-site mistakes before they get bolted in.*

## Slide 2: The Problem
- Amber knows every PO, drawing, and schedule—but **cannot see the job site**.
- Three silent failures happen daily on data center builds:
  1. **Gate:** Short deliveries signed off without catching missing boxes.
  2. **Floor:** Chillers/panels carried to the wrong floor and bolted in.
  3. **Site Walks:** Verbal decisions (*"Move Panel B to Room 302"*) clash with un-energized feeders in the schedule.

## Slide 3: Our Solution — SiteGuard
- An **MCP Server** that plugs directly into Amber.
- Joins **what the site shows** (phone photos + site-walk voice) with **what the systems know** (POs, drawings, schedule, warehouse logs).
- Outputs **instant field actions** in strict JSON with **exact proof** and **human handoff** when unsure.

## Slide 4: Architecture (Perception + Deterministic Verification)
- **Step 1 (Perception):** `gemini-2.5-flash` (or local offline parser) reads only raw labels, counts, and timestamps.
- **Step 2 (Deterministic Linker):** Strict Python engine cross-checks `purchase_orders.json`, `floorplan.json`, and `schedule.json`.
- **Step 3 (Safety Gate):** Any confidence `< 80%` or blurry/unmatched tag triggers `HUMAN_REVIEW_REQUIRED`—**zero guessing**.

## Slide 5: Live Capabilities (4 MCP Tools)
1. `verify_delivery_photo` — Gate count & damage check.
2. `verify_installation_spot` — Right equipment, right floor/room check.
3. `analyze_site_walk_decision` — Verbal change extraction + schedule/drawing clash check.
4. `locate_and_route_material` — Staging bay to final room routing.

## Slide 6: Demo Highlights (Project Helios — 20MW Data Center)
- Caught `TRANE-CHILLER-500T` on Floor 3 before bolt-down (belongs on Floor 4, `DWG-MEP-04`).
- Caught `2 missing crates` on `PO-2026-104` at Gate B.
- Caught verbal move of `EATON-PNL-480V-B` to Room 302 clashing with `SCH-302` (power not ready until Dec 20).
- Safely escalated `blurry_unreadable_tag.png` (`HUMAN_REVIEW_REQUIRED`).

## Slide 7: Built for Production Trust & Privacy
- **Zero Hallucination:** Citations come strictly from verified records (`PO-2026-101 line 1`, `SCH-302 row 18`).
- **Privacy First:** Synthetic device/driver/crew IDs only (`DEV-*`, `DRV-*`, `CREW-*`); personal names automatically stripped.
- **Unseen Data Ready:** Tested on brand-new custom project directories with `pytest` (11/11 passing).

## Slide 8: Model Profile & Economics
- Cloud VLM: `gemini-2.5-flash` (~1.5s latency, ~\$0.0012/check).
- Offline Fallback: Local Pillow + NLP (<50ms latency, \$0.00/check).
- **ROI:** Preventing a single wrong-floor chiller rig or late switchboard saves **\$50k–\$500k+** in rework and schedule delay.

## Slide 9: Team & Next Steps (Round 2)
- Team Names & Affiliations: `[Add your team names & college/company here]`
- Round 2 Roadmap: Live RTSP/smart-glasses stream ingestion + direct Amber MCP orchestration + CAD/BIM bounding-box overlay.
