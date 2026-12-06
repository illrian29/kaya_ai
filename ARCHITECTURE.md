# SiteGuard — System Architecture (Track 02: Contextual Intelligence)

## 1. Problem Statement
**Live Multi-Modal Clash, Delivery & Decision Verifier for Data Center Construction**

On large data center builds, procurement systems know what was ordered, but cannot see what is happening physically on the site:
1. **Gate Deliveries:** Trucks arrive and are signed off before anyone notices missing boxes or wrong SKUs.
2. **Floor Installations:** Crews carry equipment (chillers, switchboards, PDUs) to the wrong floor or room and bolt them in before checking drawings.
3. **Site-Walk Decisions:** Engineers make verbal changes during walks (*"Move Panel B to Room 302"*) that never reach the system and silently clash with power/MEP readiness dates in the schedule.
4. **Warehouse Routing:** Unloaded items sit in staging bays without a unified link between gate photos, bay logs, and final room destinations.

**SiteGuard** is an **MCP Server** that Amber (Kaya's procurement agent) calls to connect physical site reality (photos + site-walk voice/transcripts) with disconnected project records (`orders`, `floorplan`, `schedule`, `warehouse_log`)—returning strict structured JSON, exact source citations, and automatic human handoff when confidence is low.

---

## 2. High-Level Architecture

```text
+-------------------------------------------------------------------+
|                        AMBER (Kaya Agent)                         |
+---------------------------------+---------------------------------+
                                  | MCP (stdio / SSE)
                                  v
+-------------------------------------------------------------------+
|               SiteGuard MCP Server (FastMCP / Python)             |
|                                                                   |
|  Tools:                                                           |
|   1. verify_delivery_photo(photo_path, po_id, device_id, ...)     |
|   2. verify_installation_spot(photo_path, floor, room, ...)       |
|   3. analyze_site_walk_decision(transcript_or_audio, device_id)   |
|   4. locate_and_route_material(query)                             |
|                                                                   |
|  Resources:                                                       |
|   - siteguard://project/summary                                   |
|   - siteguard://logs/audit                                        |
+----------------+---------------------------------+----------------+
                 |                                 |
                 v                                 v
+--------------------------------+   +------------------------------+
|   Multimodal Perception Layer  |   |  Deterministic Verification  |
|                                |   |  & Cross-System Linker       |
|  - Vision: Gemini 2.5 Flash    |   |                              |
|    (or local OCR/Image parser) |   |  - Strict SKU/Model matcher  |
|  - Audio/Text: Gemini 2.5 Flash|   |  - Quantity & damage checks  |
|    (or local NLP extractor)    |   |  - Floor/Room clash engine   |
|  - Privacy Filter (strips PII) |   |  - Schedule dependency check |
+----------------+---------------+   +--------------+---------------+
                 |                                  |
                 +----------------+-----------------+
                                  |
                                  v
+-------------------------------------------------------------------+
|                     Confidence & Safety Gate                      |
|                                                                   |
|  - Computes transparent confidence (0-100)                        |
|  - If confidence < 80 or unmatched -> needs_human_review = true   |
|  - Zero hallucination: citations come ONLY from verified records  |
+---------------------------------+---------------------------------+
                                  |
                                  v
+-------------------------------------------------------------------+
|                   Project Data & Audit Store                      |
|  data/purchase_orders.json  |  data/floorplan.json                |
|  data/schedule.json         |  data/warehouse_log.json            |
|  data/audit_log.jsonl       |  data/sample_media/...              |
+-------------------------------------------------------------------+
```

---

## 3. Core Design Principles (Hackathon Requirements)

| Requirement | How SiteGuard Enforces It |
|---|---|
| **Callable by Amber (MCP)** | Built on official `mcp` (`FastMCP`) exposing 4 tools + resources over standard MCP protocol. |
| **Structured Output** | Every tool returns a strict Pydantic-validated JSON schema (`VerificationResult`). |
| **Source Citations** | Every finding includes `sources[]` with exact `system`, `record_id`, `location` (e.g., `PO-2026-104 line 2`, `DWG-MEP-04 Zone F4-402`, `photo:gate_delivery_short.png`, `audio @ 00:14`). |
| **Confidence + Human Handoff** | Every response has `confidence` (0-100) and `needs_human_review` (bool). Below `80`, status becomes `HUMAN_REVIEW_REQUIRED`—it never guesses. |
| **Zero Hallucination** | The LLM/VLM is **only** used to perceive raw text/labels/counts from photos & voice. All PO numbers, drawing zones, and schedule dates are verified deterministically against the JSON stores. |
| **Privacy (Track 02 Rule)** | Only synthetic IDs (`DEV-CAM-01`, `DRV-04`, `CREW-MEP-02`) are accepted; any person-tracking fields are rejected. |
| **Unseen Inputs** | Works on any new photo, transcript, or custom `data_dir` passed at runtime—zero hardcoded answers. |

---

## 4. Model & Cost Profile
- **Primary Multimodal Model (Optional Cloud Mode):** `gemini-2.5-flash` (vision + audio/transcript extraction).
  - Rough cost: ~\$0.0005 – \$0.002 per photo/voice check.
  - Typical latency: ~1.2s – 2.5s per run.
- **Offline / Local Fallback Mode:** Built-in deterministic image label/OCR + NLP rule engine (runs 100% locally at \$0.00 cost in < 50ms for reproducible testing without API keys).
