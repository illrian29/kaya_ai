"""End-to-end tests for the MCP server tool registry and FastAPI web console."""

from __future__ import annotations

from pathlib import Path
from fastapi.testclient import TestClient

from siteguard.mcp_server import (
    analyze_site_walk_decision,
    locate_and_route_material,
    mcp,
    verify_delivery_photo,
    verify_installation_spot,
    verify_substitution_and_clearance,
)
from siteguard.web_app import app

ROOT = Path(__file__).resolve().parent.parent
MEDIA_DIR = ROOT / "data" / "sample_media"


async def test_mcp_registers_all_four_tools() -> None:
    tools = await mcp.list_tools()
    names = {t.name for t in tools}
    assert {
        "verify_delivery_photo",
        "verify_installation_spot",
        "analyze_site_walk_decision",
        "locate_and_route_material",
        "verify_substitution_and_clearance",
    }.issubset(names)


def test_mcp_tool_functions_return_valid_structured_dicts() -> None:
    res1 = verify_installation_spot(str(MEDIA_DIR / "chiller_wrong_floor.png"), current_floor=3, current_room="301")
    assert res1["status"] == "FAIL_MISMATCH"
    assert isinstance(res1["sources"], list) and len(res1["sources"]) >= 2

    res2 = verify_delivery_photo(str(MEDIA_DIR / "gate_delivery_short.png"))
    assert res2["status"] == "FAIL_SHORTAGE"

    res3 = analyze_site_walk_decision("[00:08] Move EATON-PNL-480V-B to Room 302 and energize.")
    assert res3["status"] == "FAIL_CLASH"

    res4 = locate_and_route_material("BUSWAY-480V-800A")
    assert res4["status"] == "PASS"

    res5 = verify_substitution_and_clearance(str(MEDIA_DIR / "crac_substitute_clash.png"), current_floor=2, current_room="201")
    assert res5["status"] == "FAIL_CLASH"


def test_fastapi_endpoints_work() -> None:
    client = TestClient(app)
    r_home = client.get("/")
    assert r_home.status_code == 200
    assert "SiteGuard" in r_home.text

    r_proj = client.get("/api/project")
    assert r_proj.status_code == 200
    assert len(r_proj.json()["orders"]) == 4

    r_inst = client.post(
        "/api/verify/install",
        data={"sample_photo": "chiller_wrong_floor.png", "current_floor": "3", "current_room": "301"},
    )
    assert r_inst.status_code == 200
    assert r_inst.json()["status"] == "FAIL_MISMATCH"

    r_voice = client.post(
        "/api/verify/voice",
        json={"transcript": "[00:08] Move EATON-PNL-480V-B to Room 302 and energize."},
    )
    assert r_voice.status_code == 200
    assert r_voice.json()["status"] == "FAIL_CLASH"
