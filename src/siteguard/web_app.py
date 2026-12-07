"""FastAPI Field Console & HTTP API for SiteGuard (mirrors the MCP server tools)."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from siteguard.store import ProjectStore
from siteguard.verifier import SiteGuardVerifier

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
STATIC_DIR = ROOT_DIR / "static"

app = FastAPI(title="SiteGuard Field Console", version="0.1.0")


def _verifier() -> SiteGuardVerifier:
    return SiteGuardVerifier(ProjectStore(os.environ.get("SITEGUARD_DATA_DIR")))


class VoiceCheckRequest(BaseModel):
    transcript: str
    device_id: str = "DEV-MIC-01"
    crew_id: str = "CREW-MEP-01"


class LocateRequest(BaseModel):
    query: str
    device_id: str = "DEV-TERM-01"


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    html_path = STATIC_DIR / "index.html"
    return HTMLResponse(html_path.read_text(encoding="utf-8"))


@app.get("/api/project")
def get_project_overview() -> dict[str, Any]:
    store = _verifier().store
    media_dir = store.data_dir / "sample_media"
    sample_photos = sorted(p.name for p in media_dir.glob("*.png")) if media_dir.exists() else []
    return {
        "project": store.project_name,
        "orders": store.orders,
        "drawings": store.drawings,
        "schedule": store.schedule_tasks,
        "warehouse": store.warehouse_items,
        "sample_photos": sample_photos,
        "audit_log": store.read_audit_log(limit=15),
    }


@app.get("/api/sample_media/{filename}")
def get_sample_media(filename: str) -> FileResponse:
    store = _verifier().store
    target = (store.data_dir / "sample_media" / filename).resolve()
    return FileResponse(target)


@app.post("/api/verify/delivery")
async def api_verify_delivery(
    sample_photo: str | None = Form(default=None),
    file: UploadFile | None = File(default=None),
    po_id: str | None = Form(default=None),
    device_id: str = Form(default="DEV-CAM-02"),
    driver_id: str = Form(default="DRV-04"),
    observed_text: str | None = Form(default=None),
    observed_count: int | None = Form(default=None),
) -> dict[str, Any]:
    v = _verifier()
    if file and file.filename:
        suffix = Path(file.filename).suffix or ".png"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(await file.read())
            tmp_path = Path(tmp.name)
        try:
            res = v.verify_delivery_photo(
                tmp_path,
                po_id=po_id or None,
                device_id=device_id,
                driver_id=driver_id,
                observed_text=observed_text or None,
                observed_count=observed_count,
            )
            return res.model_dump()
        finally:
            tmp_path.unlink(missing_ok=True)

    photo_path = v.store.data_dir / "sample_media" / (sample_photo or "gate_delivery_short.png")
    return v.verify_delivery_photo(
        photo_path,
        po_id=po_id or None,
        device_id=device_id,
        driver_id=driver_id,
        observed_text=observed_text or None,
        observed_count=observed_count,
    ).model_dump()


@app.post("/api/verify/install")
async def api_verify_install(
    sample_photo: str | None = Form(default=None),
    file: UploadFile | None = File(default=None),
    current_floor: int = Form(...),
    current_room: str = Form(...),
    device_id: str = Form(default="DEV-CAM-03"),
    crew_id: str = Form(default="CREW-MEP-01"),
    observed_text: str | None = Form(default=None),
) -> dict[str, Any]:
    v = _verifier()
    if file and file.filename:
        suffix = Path(file.filename).suffix or ".png"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(await file.read())
            tmp_path = Path(tmp.name)
        try:
            res = v.verify_installation_spot(
                tmp_path,
                current_floor=current_floor,
                current_room=current_room,
                device_id=device_id,
                crew_id=crew_id,
                observed_text=observed_text or None,
            )
            return res.model_dump()
        finally:
            tmp_path.unlink(missing_ok=True)

    photo_path = v.store.data_dir / "sample_media" / (sample_photo or "chiller_wrong_floor.png")
    return v.verify_installation_spot(
        photo_path,
        current_floor=current_floor,
        current_room=current_room,
        device_id=device_id,
        crew_id=crew_id,
        observed_text=observed_text or None,
    ).model_dump()


@app.post("/api/verify/voice")
def api_verify_voice(req: VoiceCheckRequest) -> dict[str, Any]:
    return _verifier().analyze_site_walk_decision(
        transcript=req.transcript,
        device_id=req.device_id,
        crew_id=req.crew_id,
    ).model_dump()


@app.post("/api/locate")
def api_locate(req: LocateRequest) -> dict[str, Any]:
    return _verifier().locate_and_route_material(
        query=req.query,
        device_id=req.device_id,
    ).model_dump()


@app.post("/api/verify/substitution")
async def api_verify_substitution(
    sample_photo: str | None = Form(default=None),
    file: UploadFile | None = File(default=None),
    current_floor: int = Form(...),
    current_room: str = Form(...),
    device_id: str = Form(default="DEV-CAM-04"),
    crew_id: str = Form(default="CREW-MEP-01"),
    observed_text: str | None = Form(default=None),
) -> dict[str, Any]:
    v = _verifier()
    if file and file.filename:
        suffix = Path(file.filename).suffix or ".png"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(await file.read())
            tmp_path = Path(tmp.name)
        try:
            return v.verify_substitution_and_clearance(
                tmp_path,
                current_floor=current_floor,
                current_room=current_room,
                device_id=device_id,
                crew_id=crew_id,
                observed_text=observed_text or None,
            ).model_dump()
        finally:
            tmp_path.unlink(missing_ok=True)

    photo_path = v.store.data_dir / "sample_media" / (sample_photo or "crac_substitute_clash.png")
    return v.verify_substitution_and_clearance(
        photo_path,
        current_floor=current_floor,
        current_room=current_room,
        device_id=device_id,
        crew_id=crew_id,
        observed_text=observed_text or None,
    ).model_dump()


if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
