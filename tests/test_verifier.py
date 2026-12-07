"""Unit and unseen-input tests for SiteGuard verification & safety gates."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw

from siteguard.store import ProjectStore, sanitize_actor_id
from siteguard.verifier import SiteGuardVerifier

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
MEDIA_DIR = DATA_DIR / "sample_media"


def test_chiller_wrong_floor_is_caught() -> None:
    verifier = SiteGuardVerifier(ProjectStore(DATA_DIR))
    res = verifier.verify_installation_spot(
        MEDIA_DIR / "chiller_wrong_floor.png",
        current_floor=3,
        current_room="301",
    )
    assert res.status == "FAIL_MISMATCH"
    assert res.confidence >= 90
    assert res.needs_human_review is False
    assert any(s.record_id == "PO-2026-101" for s in res.sources)
    assert any(s.record_id == "DWG-MEP-04" for s in res.sources)


def test_switchboard_correct_spot_passes() -> None:
    verifier = SiteGuardVerifier(ProjectStore(DATA_DIR))
    res = verifier.verify_installation_spot(
        MEDIA_DIR / "switchboard_correct.png",
        current_floor=1,
        current_room="101",
    )
    assert res.status == "PASS"
    assert res.confidence >= 90
    assert res.needs_human_review is False


def test_gate_delivery_shortage_detected() -> None:
    verifier = SiteGuardVerifier(ProjectStore(DATA_DIR))
    res = verifier.verify_delivery_photo(
        MEDIA_DIR / "gate_delivery_short.png",
    )
    assert res.status == "FAIL_SHORTAGE"
    assert res.findings["shortage"] == 2
    assert any(s.record_id == "PO-2026-104" for s in res.sources)


def test_blurry_photo_triggers_human_handoff() -> None:
    verifier = SiteGuardVerifier(ProjectStore(DATA_DIR))
    res = verifier.verify_installation_spot(
        MEDIA_DIR / "blurry_unreadable_tag.png",
        current_floor=2,
        current_room="201",
    )
    assert res.status == "HUMAN_REVIEW_REQUIRED"
    assert res.needs_human_review is True
    assert res.confidence < 80


def test_site_walk_voice_catches_schedule_and_drawing_clash() -> None:
    verifier = SiteGuardVerifier(ProjectStore(DATA_DIR))
    res = verifier.analyze_site_walk_decision(
        "[00:08] Move EATON-PNL-480V-B from Room 301 to Room 302 and energize it tomorrow."
    )
    assert res.status == "FAIL_CLASH"
    assert len(res.findings["clashes"]) >= 1
    assert any(s.record_id == "SCH-302" for s in res.sources)


def test_locate_and_route_material() -> None:
    verifier = SiteGuardVerifier(ProjectStore(DATA_DIR))
    res = verifier.locate_and_route_material("BUSWAY-480V-800A")
    assert res.status == "PASS"
    assert "HOLD-QUARANTINE-GATE-B" in res.summary
    assert "Floor 2, Room 204" in res.summary


def test_unseen_custom_dataset_and_zero_hallucination(tmp_path: Path) -> None:
    """Ensure SiteGuard works on brand-new unseen data without hardcoded answers."""
    (tmp_path / "purchase_orders.json").write_text(
        json.dumps(
            {
                "project": "Unseen Site B",
                "orders": [
                    {
                        "po_id": "PO-9999-001",
                        "vendor_id": "VND-TEST",
                        "vendor_name": "Test Generator Co",
                        "delivery_gate": "GATE-Z",
                        "lines": [
                            {
                                "line": 1,
                                "sku": "GEN-2000KW-CAT",
                                "ordered_qty": 3,
                                "unit": "unit",
                                "target_floor": 1,
                                "target_room": "105",
                            }
                        ],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "floorplan.json").write_text(
        json.dumps(
            {
                "drawings": [
                    {
                        "drawing_id": "DWG-UNSEEN-1",
                        "floor": 1,
                        "room": "105",
                        "zone_name": "Generator Yard",
                        "allowed_skus": ["GEN-2000KW-CAT"],
                        "power_ready": True,
                        "notes": "Acoustic enclosure.",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    photo = tmp_path / "unseen_gen.png"
    img = Image.new("RGB", (600, 300), color=(240, 240, 240))
    d = ImageDraw.Draw(img)
    d.rectangle([20, 20, 580, 280], outline=(0, 0, 0), width=4)
    d.text((40, 60), "SKU: GEN-2000KW-CAT PO: PO-9999-001 COUNT: 3", fill=(0, 0, 0))
    img.save(photo)

    verifier = SiteGuardVerifier(ProjectStore(tmp_path))
    ok = verifier.verify_delivery_photo(
        photo,
        observed_text="SKU: GEN-2000KW-CAT PO: PO-9999-001 COUNT: 3",
    )
    assert ok.status == "PASS"
    assert any(s.record_id == "PO-9999-001" for s in ok.sources)

    # Unknown SKU must never be guessed or invented
    unknown = verifier.verify_installation_spot(
        photo,
        current_floor=1,
        current_room="105",
        observed_text="SKU: FAKE-999-UNKNOWN",
    )
    assert unknown.status == "HUMAN_REVIEW_REQUIRED"
    assert unknown.needs_human_review is True


def test_privacy_sanitizes_personal_names() -> None:
    assert sanitize_actor_id("DEV-CAM-01", "DEV") == "DEV-CAM-01"
    assert sanitize_actor_id("Ramesh Kumar", "DRV") == "DRV-ANON"


def test_substitution_clearance_clash_caught() -> None:
    verifier = SiteGuardVerifier(ProjectStore(DATA_DIR))
    res = verifier.verify_substitution_and_clearance(
        MEDIA_DIR / "crac_substitute_clash.png",
        current_floor=2,
        current_room="201",
    )
    assert res.status == "FAIL_CLASH"
    assert res.findings["shortfall_mm"] == 300
    assert any(s.record_id == "SUB-2026-09" for s in res.sources)
    assert any(s.record_id == "DWG-MEP-02" for s in res.sources)


def test_unapproved_substitution_is_rejected() -> None:
    verifier = SiteGuardVerifier(ProjectStore(DATA_DIR))
    res = verifier.verify_substitution_and_clearance(
        MEDIA_DIR / "crac_substitute_clash.png",
        current_floor=2,
        current_room="201",
        observed_text="SKU: UNKNOWN-BRAND-999",
    )
    assert res.status == "FAIL_MISMATCH"
    assert "UNAPPROVED SUBSTITUTION" in res.summary
