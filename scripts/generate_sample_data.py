"""Generate synthetic Project Helios (20MW Data Center) records and realistic site photos.

Data provenance: 100% synthetic dataset created for Track 02 testing.
Uses only synthetic device IDs (DEV-*), driver IDs (DRV-*), and crew IDs (CREW-*).
No real individuals or confidential client data are included.
"""

from __future__ import annotations

import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont, PngImagePlugin

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
MEDIA_DIR = DATA_DIR / "sample_media"


def _load_font(size: int) -> ImageFont.ImageFont:
    for candidate in ("consola.ttf", "arial.ttf", "DejaVuSansMono.ttf"):
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()


def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def generate_records() -> None:
    purchase_orders = {
        "project": "Project Helios — 20MW Data Center (Navi Mumbai)",
        "orders": [
            {
                "po_id": "PO-2026-101",
                "vendor_id": "VND-TRANE-IN",
                "vendor_name": "Trane Commercial HVAC India",
                "delivery_gate": "GATE-A",
                "expected_date": "2026-12-06",
                "lines": [
                    {
                        "line": 1,
                        "sku": "TRANE-CHILLER-500T",
                        "description": "500-Ton Centrifugal Water-Cooled Chiller",
                        "ordered_qty": 2,
                        "unit": "unit",
                        "serial_numbers": ["TRN-88412", "TRN-88413"],
                        "target_floor": 4,
                        "target_room": "402",
                    }
                ],
            },
            {
                "po_id": "PO-2026-102",
                "vendor_id": "VND-EATON-PWR",
                "vendor_name": "Eaton Power Systems",
                "delivery_gate": "GATE-A",
                "expected_date": "2026-12-05",
                "lines": [
                    {
                        "line": 1,
                        "sku": "EATON-SWBD-480V-3200A",
                        "description": "480V Main Switchboard 3200A",
                        "ordered_qty": 1,
                        "unit": "unit",
                        "serial_numbers": ["ETN-44901"],
                        "target_floor": 1,
                        "target_room": "101",
                    },
                    {
                        "line": 2,
                        "sku": "EATON-PNL-480V-B",
                        "description": "480V Distribution Panel B",
                        "ordered_qty": 2,
                        "unit": "unit",
                        "serial_numbers": ["ETN-44910", "ETN-44911"],
                        "target_floor": 3,
                        "target_room": "301",
                    },
                ],
            },
            {
                "po_id": "PO-2026-103",
                "vendor_id": "VND-VERTIV-THM",
                "vendor_name": "Vertiv Thermal Management",
                "delivery_gate": "GATE-B",
                "expected_date": "2026-12-07",
                "lines": [
                    {
                        "line": 1,
                        "sku": "VERTIV-CRAC-120KW",
                        "description": "120kW Perimeter CRAC Cooling Unit",
                        "ordered_qty": 4,
                        "unit": "unit",
                        "serial_numbers": ["VRT-201", "VRT-202", "VRT-203", "VRT-204"],
                        "target_floor": 2,
                        "target_room": "201",
                    }
                ],
            },
            {
                "po_id": "PO-2026-104",
                "vendor_id": "VND-STARLINE-BUS",
                "vendor_name": "Starline Track Busway",
                "delivery_gate": "GATE-B",
                "expected_date": "2026-12-06",
                "lines": [
                    {
                        "line": 1,
                        "sku": "BUSWAY-480V-800A",
                        "description": "800A Overhead Copper Busway 3m Stick",
                        "ordered_qty": 10,
                        "unit": "crate",
                        "serial_numbers": [],
                        "target_floor": 2,
                        "target_room": "204",
                    }
                ],
            },
        ],
    }

    floorplan = {
        "drawings": [
            {
                "drawing_id": "DWG-MEP-01",
                "floor": 1,
                "room": "101",
                "zone_name": "Main Electrical Room A",
                "allowed_skus": ["EATON-SWBD-480V-3200A"],
                "power_ready": True,
                "front_clearance_mm": 1500,
                "notes": "Requires 3200A concrete pad clearance.",
            },
            {
                "drawing_id": "DWG-MEP-02",
                "floor": 2,
                "room": "201",
                "zone_name": "Data Hall 2A Perimeter",
                "allowed_skus": ["VERTIV-CRAC-120KW"],
                "power_ready": True,
                "front_clearance_mm": 900,
                "notes": "Raised floor 900mm. Max 900mm front service aisle.",
            },
            {
                "drawing_id": "DWG-MEP-02",
                "floor": 2,
                "room": "204",
                "zone_name": "Data Hall 2B Busway Corridor",
                "allowed_skus": ["BUSWAY-480V-800A"],
                "power_ready": True,
                "front_clearance_mm": 1000,
                "notes": "Overhead strut hangers installed.",
            },
            {
                "drawing_id": "DWG-MEP-03",
                "floor": 3,
                "room": "301",
                "zone_name": "Floor 3 Electrical Closet",
                "allowed_skus": ["EATON-PNL-480V-B"],
                "power_ready": True,
                "front_clearance_mm": 1100,
                "notes": "No chilled water risers in Room 301.",
            },
            {
                "drawing_id": "DWG-MEP-03",
                "floor": 3,
                "room": "302",
                "zone_name": "Data Hall 3B Expansion",
                "allowed_skus": ["VERTIV-CRAC-120KW"],
                "power_ready": False,
                "front_clearance_mm": 1200,
                "notes": "480V feeder conduit NOT energized yet.",
            },
            {
                "drawing_id": "DWG-MEP-04",
                "floor": 4,
                "room": "402",
                "zone_name": "Roof Plant Room 402",
                "allowed_skus": ["TRANE-CHILLER-500T"],
                "power_ready": True,
                "front_clearance_mm": 1800,
                "notes": "Reinforced structural slab + 300mm condenser lines.",
            },
        ]
    }

    schedule = {
        "tasks": [
            {
                "task_id": "SCH-101",
                "row": 12,
                "floor": 1,
                "room": "101",
                "activity": "480V Main Switchboard Energization",
                "ready_date": "2026-12-06",
                "status": "READY",
                "dependencies": [],
            },
            {
                "task_id": "SCH-204",
                "row": 15,
                "floor": 2,
                "room": "204",
                "activity": "Overhead Busway Hanging",
                "ready_date": "2026-12-06",
                "status": "READY",
                "dependencies": ["PO-2026-104"],
            },
            {
                "task_id": "SCH-302",
                "row": 18,
                "floor": 3,
                "room": "302",
                "activity": "Room 302 480V Feeder Energization",
                "ready_date": "2026-12-20",
                "status": "NOT_READY",
                "blocking_reason": "480V feeder conduit termination pending until 2026-12-20",
                "dependencies": ["EATON-PNL-480V-B"],
            },
            {
                "task_id": "SCH-402",
                "row": 22,
                "floor": 4,
                "room": "402",
                "activity": "Chiller Rigging & Bolt-Down",
                "ready_date": "2026-12-06",
                "status": "READY",
                "dependencies": ["PO-2026-101"],
            },
        ]
    }

    warehouse_log = {
        "items": [
            {
                "sku": "EATON-SWBD-480V-3200A",
                "po_id": "PO-2026-102",
                "serial_number": "ETN-44901",
                "qty_on_hand": 1,
                "current_location": "STAGING-BAY-A1",
                "last_seen_gate": "GATE-A",
                "last_photo": "switchboard_correct.png",
                "last_seen_at": "2026-12-05T14:20:00+05:30",
                "device_id": "DEV-CAM-01",
                "driver_id": "DRV-02",
            },
            {
                "sku": "TRANE-CHILLER-500T",
                "po_id": "PO-2026-101",
                "serial_number": "TRN-88412",
                "qty_on_hand": 1,
                "current_location": "RIGGING-CORRIDOR-F3",
                "last_seen_gate": "GATE-A",
                "last_photo": "chiller_wrong_floor.png",
                "last_seen_at": "2026-12-06T09:10:00+05:30",
                "device_id": "DEV-CAM-03",
                "driver_id": "DRV-01",
            },
            {
                "sku": "BUSWAY-480V-800A",
                "po_id": "PO-2026-104",
                "serial_number": None,
                "qty_on_hand": 8,
                "current_location": "HOLD-QUARANTINE-GATE-B",
                "last_seen_gate": "GATE-B",
                "last_photo": "gate_delivery_short.png",
                "last_seen_at": "2026-12-06T10:05:00+05:30",
                "device_id": "DEV-CAM-02",
                "driver_id": "DRV-04",
            },
        ]
    }

    site_walk_transcripts = {
        "recordings": [
            {
                "recording_id": "REC-WALK-01",
                "device_id": "DEV-MIC-02",
                "crew_id": "CREW-MEP-02",
                "recorded_at": "2026-12-06T09:45:00+05:30",
                "transcript": (
                    "[00:08] Move Panel B (EATON-PNL-480V-B) from Room 301 to Room 302 "
                    "and energize it tomorrow morning. "
                    "[00:22] Hold the 8 busway crates (BUSWAY-480V-800A) in Bay B2 until Starline ships the missing 2 crates."
                ),
            }
        ]
    }

    submittals = {
        "substitutions": [
            {
                "submittal_id": "SUB-2026-09",
                "po_id": "PO-2026-103",
                "original_sku": "VERTIV-CRAC-120KW",
                "substitute_sku": "STULZ-CRAC-120KW-ALT",
                "stamp": "APPROVED_AS_NOTED",
                "required_front_clearance_mm": 1200,
                "condition_note": "Approved ONLY if front service clearance >= 1200mm for coil pull.",
            },
            {
                "submittal_id": "SUB-2026-10",
                "po_id": "PO-2026-102",
                "original_sku": "EATON-PNL-480V-B",
                "substitute_sku": "SCHNEIDER-PNL-480V-ALT",
                "stamp": "APPROVED_AS_NOTED",
                "required_front_clearance_mm": 1000,
                "condition_note": "Approved with 1000mm NEC working clearance.",
            },
        ]
    }

    write_json(DATA_DIR / "purchase_orders.json", purchase_orders)
    write_json(DATA_DIR / "floorplan.json", floorplan)
    write_json(DATA_DIR / "schedule.json", schedule)
    write_json(DATA_DIR / "warehouse_log.json", warehouse_log)
    write_json(DATA_DIR / "site_walk_transcripts.json", site_walk_transcripts)
    write_json(DATA_DIR / "submittals.json", submittals)


def _save_png_with_meta(img: Image.Image, path: Path, meta_text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pnginfo = PngImagePlugin.PngInfo()
    pnginfo.add_text("SiteGuardLabel", meta_text)
    img.save(path, format="PNG", pnginfo=pnginfo)


def generate_photos() -> None:
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    font_lg = _load_font(28)
    font_md = _load_font(20)
    font_sm = _load_font(16)

    # 1. Gate delivery short (8 crates instead of 10)
    img1 = Image.new("RGB", (900, 560), color=(238, 236, 230))
    d1 = ImageDraw.Draw(img1)
    d1.rectangle([20, 20, 880, 90], fill=(24, 24, 27))
    d1.text((40, 40), "GATE-B RECEIVING BAY | PO-2026-104 | BUSWAY-480V-800A", fill=(255, 255, 255), font=font_md)
    for i in range(8):
        col = i % 4
        row = i // 4
        x0 = 45 + col * 205
        y0 = 125 + row * 190
        d1.rectangle([x0, y0, x0 + 180, y0 + 160], fill=(214, 185, 140), outline=(60, 45, 30), width=3)
        d1.rectangle([x0 + 15, y0 + 15, x0 + 165, y0 + 65], fill=(250, 250, 248), outline=(24, 24, 27), width=2)
        d1.text((x0 + 25, y0 + 28), f"CRATE #{i+1}", fill=(24, 24, 27), font=font_md)
        d1.text((x0 + 20, y0 + 85), "BUSWAY-480V-800A", fill=(24, 24, 27), font=font_sm)
        d1.text((x0 + 20, y0 + 115), "PO-2026-104", fill=(180, 60, 10), font=font_sm)
    d1.text((40, 515), "DRIVER: DRV-04 | VISIBLE COUNT: 8 CRATES", fill=(24, 24, 27), font=font_md)
    _save_png_with_meta(
        img1,
        MEDIA_DIR / "gate_delivery_short.png",
        "PO-2026-104 | SKU: BUSWAY-480V-800A | COUNT: 8 | GATE: GATE-B | DRIVER: DRV-04",
    )

    # 2. Chiller on wrong floor (Floor 3 instead of Floor 4)
    img2 = Image.new("RGB", (900, 520), color=(215, 220, 224))
    d2 = ImageDraw.Draw(img2)
    d2.rectangle([60, 50, 840, 470], fill=(248, 247, 244), outline=(24, 24, 27), width=4)
    d2.rectangle([60, 50, 840, 125], fill=(234, 88, 12))
    d2.text((90, 72), "EQUIPMENT NAMEPLATE — INDUSTRIAL HVAC", fill=(255, 255, 255), font=font_lg)
    d2.text((95, 165), "MODEL / SKU : TRANE-CHILLER-500T", fill=(24, 24, 27), font=font_lg)
    d2.text((95, 220), "SERIAL NO.  : TRN-88412", fill=(24, 24, 27), font=font_md)
    d2.text((95, 270), "PURCHASE ORD: PO-2026-101", fill=(24, 24, 27), font=font_md)
    d2.text((95, 320), "DESCRIPTION : 500-Ton Centrifugal Water-Cooled Chiller", fill=(63, 63, 70), font=font_md)
    d2.rectangle([95, 380, 805, 435], fill=(24, 24, 27))
    d2.text((115, 396), "SITE TAG: SCANNED AT FLOOR 3 - ROOM 301 | DEV-CAM-03", fill=(250, 204, 21), font=font_md)
    _save_png_with_meta(
        img2,
        MEDIA_DIR / "chiller_wrong_floor.png",
        "SKU: TRANE-CHILLER-500T | SN: TRN-88412 | PO: PO-2026-101",
    )

    # 3. Switchboard correct floor (Floor 1, Room 101)
    img3 = Image.new("RGB", (900, 520), color=(220, 224, 220))
    d3 = ImageDraw.Draw(img3)
    d3.rectangle([60, 50, 840, 470], fill=(248, 247, 244), outline=(24, 24, 27), width=4)
    d3.rectangle([60, 50, 840, 125], fill=(21, 128, 61))
    d3.text((90, 72), "EQUIPMENT NAMEPLATE — 480V SWITCHGEAR", fill=(255, 255, 255), font=font_lg)
    d3.text((95, 165), "MODEL / SKU : EATON-SWBD-480V-3200A", fill=(24, 24, 27), font=font_lg)
    d3.text((95, 220), "SERIAL NO.  : ETN-44901", fill=(24, 24, 27), font=font_md)
    d3.text((95, 270), "PURCHASE ORD: PO-2026-102", fill=(24, 24, 27), font=font_md)
    d3.text((95, 320), "DESCRIPTION : 480V Main Switchboard 3200A", fill=(63, 63, 70), font=font_md)
    d3.rectangle([95, 380, 805, 435], fill=(24, 24, 27))
    d3.text((115, 396), "SITE TAG: SCANNED AT FLOOR 1 - ROOM 101 | DEV-CAM-01", fill=(134, 239, 172), font=font_md)
    _save_png_with_meta(
        img3,
        MEDIA_DIR / "switchboard_correct.png",
        "SKU: EATON-SWBD-480V-3200A | SN: ETN-44901 | PO: PO-2026-102",
    )

    # 4. Blurry unreadable tag (triggers HUMAN_REVIEW_REQUIRED)
    img4 = Image.new("RGB", (900, 520), color=(190, 190, 185))
    d4 = ImageDraw.Draw(img4)
    d4.rectangle([100, 90, 800, 420], fill=(225, 222, 215), outline=(120, 120, 120), width=3)
    d4.text((150, 180), "SKU: ???-????-??00?", fill=(145, 145, 140), font=font_lg)
    d4.text((150, 240), "PO : ??-202?-???", fill=(150, 150, 145), font=font_md)
    img4 = img4.filter(ImageFilter.GaussianBlur(radius=9))
    _save_png_with_meta(
        img4,
        MEDIA_DIR / "blurry_unreadable_tag.png",
        "",
    )

    # 5. Approved-as-Noted Substitute CRAC unit (clearance clash in Room 201)
    img5 = Image.new("RGB", (900, 520), color=(220, 222, 226))
    d5 = ImageDraw.Draw(img5)
    d5.rectangle([60, 50, 840, 470], fill=(248, 247, 244), outline=(24, 24, 27), width=4)
    d5.rectangle([60, 50, 840, 125], fill=(180, 83, 9))
    d5.text((90, 72), "EQUIPMENT NAMEPLATE — SUBSTITUTE CRAC UNIT", fill=(255, 255, 255), font=font_lg)
    d5.text((95, 165), "MODEL / SKU : STULZ-CRAC-120KW-ALT", fill=(24, 24, 27), font=font_lg)
    d5.text((95, 220), "SERIAL NO.  : STZ-9901", fill=(24, 24, 27), font=font_md)
    d5.text((95, 270), "PURCHASE ORD: PO-2026-103 (SUBSTITUTE)", fill=(24, 24, 27), font=font_md)
    d5.text((95, 320), "NOTE        : Coil-pull clearance 1200mm required", fill=(63, 63, 70), font=font_md)
    d5.rectangle([95, 380, 805, 435], fill=(24, 24, 27))
    d5.text((115, 396), "SITE TAG: SCANNED AT FLOOR 2 - ROOM 201 | DEV-CAM-04", fill=(253, 224, 71), font=font_md)
    _save_png_with_meta(
        img5,
        MEDIA_DIR / "crac_substitute_clash.png",
        "SKU: STULZ-CRAC-120KW-ALT | SN: STZ-9901 | PO: PO-2026-103",
    )


if __name__ == "__main__":
    generate_records()
    generate_photos()
    print(f"Generated Project Helios dataset in {DATA_DIR}")
