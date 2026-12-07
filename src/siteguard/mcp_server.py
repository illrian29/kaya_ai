"""SiteGuard MCP Server — Callable by Amber over the Model Context Protocol (MCP)."""

from __future__ import annotations

import json
import os
from typing import Any

from mcp.server.fastmcp import FastMCP

from siteguard.store import ProjectStore
from siteguard.verifier import SiteGuardVerifier

mcp = FastMCP(
    "siteguard",
    instructions=(
        "SiteGuard verifies construction site reality (delivery photos, installation spot photos, "
        "site-walk voice decisions, and warehouse locations) against purchase orders, floorplans, "
        "and schedules. Always inspect `needs_human_review` and `sources` before acting."
    ),
)


def _get_verifier() -> SiteGuardVerifier:
    data_dir = os.environ.get("SITEGUARD_DATA_DIR")
    return SiteGuardVerifier(ProjectStore(data_dir))


@mcp.tool()
def verify_delivery_photo(
    photo_path: str,
    po_id: str | None = None,
    device_id: str = "DEV-CAM-01",
    driver_id: str = "DRV-01",
    observed_text: str | None = None,
    observed_count: int | None = None,
) -> dict[str, Any]:
    """Verify a gate delivery photo against purchase orders (count, SKU, damage, and citations)."""
    return _get_verifier().verify_delivery_photo(
        photo_path=photo_path,
        po_id=po_id,
        device_id=device_id,
        driver_id=driver_id,
        observed_text=observed_text,
        observed_count=observed_count,
    ).model_dump()


@mcp.tool()
def verify_installation_spot(
    photo_path: str,
    current_floor: int,
    current_room: str,
    device_id: str = "DEV-CAM-01",
    crew_id: str = "CREW-01",
    observed_text: str | None = None,
) -> dict[str, Any]:
    """Verify whether equipment in a site photo belongs in the crew's current floor and room."""
    return _get_verifier().verify_installation_spot(
        photo_path=photo_path,
        current_floor=current_floor,
        current_room=current_room,
        device_id=device_id,
        crew_id=crew_id,
        observed_text=observed_text,
    ).model_dump()


@mcp.tool()
def analyze_site_walk_decision(
    transcript: str,
    device_id: str = "DEV-MIC-01",
    crew_id: str = "CREW-MEP-01",
    audio_path: str | None = None,
) -> dict[str, Any]:
    """Extract verbal site-walk decisions and flag any clashes with floorplan drawings or schedule."""
    return _get_verifier().analyze_site_walk_decision(
        transcript=transcript,
        device_id=device_id,
        crew_id=crew_id,
        audio_path=audio_path,
    ).model_dump()


@mcp.tool()
def locate_and_route_material(
    query: str,
    device_id: str = "DEV-TERM-01",
) -> dict[str, Any]:
    """Locate staged material in warehouse/gate logs and return its final floor/room route."""
    return _get_verifier().locate_and_route_material(
        query=query,
        device_id=device_id,
    ).model_dump()


@mcp.tool()
def verify_substitution_and_clearance(
    photo_path: str,
    current_floor: int,
    current_room: str,
    device_id: str = "DEV-CAM-04",
    crew_id: str = "CREW-MEP-01",
    observed_text: str | None = None,
) -> dict[str, Any]:
    """Verify equipment substitutions against Approved-as-Noted submittals and room clearance."""
    return _get_verifier().verify_substitution_and_clearance(
        photo_path=photo_path,
        current_floor=current_floor,
        current_room=current_room,
        device_id=device_id,
        crew_id=crew_id,
        observed_text=observed_text,
    ).model_dump()


@mcp.resource("siteguard://project/summary")
def get_project_summary() -> str:
    """Return high-level counts of orders, drawings, schedule tasks, and staged items."""
    store = _get_verifier().store
    return json.dumps(
        {
            "project": store.project_name,
            "orders_count": len(store.orders),
            "drawings_count": len(store.drawings),
            "schedule_tasks_count": len(store.schedule_tasks),
            "warehouse_items_count": len(store.warehouse_items),
        },
        indent=2,
    )


@mcp.resource("siteguard://logs/audit")
def get_audit_logs() -> str:
    """Return recent SiteGuard verification audit trail entries."""
    return json.dumps(_get_verifier().store.read_audit_log(limit=25), indent=2)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
