"""Multimodal perception layer (Cloud Gemini 2.5 Flash + Local Offline Fallback)."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from PIL import Image, ImageFilter, ImageStat

from siteguard.models import ExtractedVisualData, ExtractedVoiceDecision

_PO_RE = re.compile(r"\b(PO-\d{4}-\d{3,5})\b", re.IGNORECASE)
_SKU_RE = re.compile(r"\b([A-Z]{2,10}-[A-Z0-9]{2,10}(?:-[A-Z0-9]{1,10}){1,3})\b")
_SN_RE = re.compile(r"\b(?:SN|SERIAL(?:\s*NO\.?)?)\s*[:#]?\s*([A-Z0-9-]{4,20})\b", re.IGNORECASE)
_COUNT_RE = re.compile(r"\b(?:COUNT|QTY|QUANTITY)\s*[:#]?\s*(\d+)\b", re.IGNORECASE)
_TIMESTAMP_RE = re.compile(r"\[(\d{2}:\d{2})\]\s*")
_ROOM_MOVE_RE = re.compile(
    r"(?:from\s+room\s+([A-Za-z0-9-]+)\s+)?to\s+room\s+([A-Za-z0-9-]+)",
    re.IGNORECASE,
)
_FLOOR_RE = re.compile(r"\bfloor\s+(\d+)\b", re.IGNORECASE)
_DATE_RE = re.compile(r"\b(20\d{2}-\d{2}-\d{2}|tomorrow|today)\b", re.IGNORECASE)


def measure_image_clarity(photo_path: Path) -> int:
    """Measure pixel edge sharpness (0-100) using Pillow edge variance."""
    with Image.open(photo_path) as img:
        gray = img.convert("L")
        edges = gray.filter(ImageFilter.FIND_EDGES)
        stddev = ImageStat.Stat(edges).stddev[0]
        # Typical sharp industrial label has stddev ~25-60; heavily blurred has < 8
        score = int(min(100, max(0, (stddev / 30.0) * 100)))
        return score


def _extract_fields_from_text(text: str) -> dict[str, Any]:
    po_match = _PO_RE.search(text)
    po_id = po_match.group(1).upper() if po_match else None

    sku = None
    for candidate in _SKU_RE.findall(text.upper()):
        if candidate.startswith("PO-") or candidate.startswith("DRV-") or candidate.startswith("DEV-"):
            continue
        if candidate.startswith("GATE-") or candidate.startswith("ROOM-"):
            continue
        sku = candidate
        break

    sn_match = _SN_RE.search(text)
    serial_number = sn_match.group(1).upper() if sn_match else None

    cnt_match = _COUNT_RE.search(text)
    observed_count = int(cnt_match.group(1)) if cnt_match else None

    damage_detected = any(w in text.lower() for w in ("damaged", "dented", "broken", "cracked", "wet"))
    return {
        "po_id": po_id,
        "sku": sku,
        "serial_number": serial_number,
        "observed_count": observed_count,
        "damage_detected": damage_detected,
    }


def _call_gemini_vision(photo_path: Path) -> dict[str, Any] | None:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        img_bytes = photo_path.read_bytes()
        mime = "image/png" if photo_path.suffix.lower() == ".png" else "image/jpeg"
        prompt = (
            "You are a construction site perception parser. Extract ONLY what is visibly legible in this photo. "
            "Never guess or invent missing characters. Return strict JSON with keys: "
            "sku (string or null), serial_number (string or null), po_id (string or null), "
            "observed_count (integer or null), damage_detected (boolean), raw_text (string), "
            "legible (boolean)."
        )
        resp = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[
                types.Part.from_bytes(data=img_bytes, mime_type=mime),
                prompt,
            ],
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
        return json.loads(resp.text)
    except Exception:
        return None


def perceive_site_photo(
    photo_path: Path,
    observed_text: str | None = None,
    observed_count: int | None = None,
) -> ExtractedVisualData:
    """Extract structured visual fields from a site photo without guessing."""
    clarity = measure_image_clarity(photo_path)

    if observed_text is None and os.environ.get("GEMINI_API_KEY"):
        cloud_data = _call_gemini_vision(photo_path)
        if cloud_data is not None:
            legible = bool(cloud_data.get("legible", True))
            final_clarity = clarity if legible else min(clarity, 30)
            return ExtractedVisualData(
                sku=cloud_data.get("sku"),
                serial_number=cloud_data.get("serial_number"),
                po_id=cloud_data.get("po_id"),
                observed_count=observed_count if observed_count is not None else cloud_data.get("observed_count"),
                damage_detected=bool(cloud_data.get("damage_detected", False)),
                raw_text=str(cloud_data.get("raw_text", "")),
                clarity_score=final_clarity,
                mode="cloud_gemini",
                model_used="gemini-2.5-flash",
                estimated_cost_usd=0.0012,
            )

    raw_text = observed_text or ""
    if not raw_text:
        with Image.open(photo_path) as img:
            raw_text = str(img.info.get("SiteGuardLabel", ""))

    parsed = _extract_fields_from_text(raw_text)
    count_val = observed_count if observed_count is not None else parsed["observed_count"]

    # If image is blurry or nothing could be read, force low clarity so safety gate triggers
    if clarity < 25 or (not parsed["sku"] and not parsed["po_id"]):
        clarity = min(clarity, 35)

    return ExtractedVisualData(
        sku=parsed["sku"],
        serial_number=parsed["serial_number"],
        po_id=parsed["po_id"],
        observed_count=count_val,
        damage_detected=parsed["damage_detected"],
        raw_text=raw_text,
        clarity_score=clarity,
        mode="offline_local",
        model_used="local-pillow-parser",
        estimated_cost_usd=0.0,
    )


def perceive_site_walk(
    transcript: str,
    audio_path: Path | None = None,
) -> tuple[list[ExtractedVoiceDecision], str, float]:
    """Parse site-walk voice audio or transcript into structured decisions."""
    text = transcript.strip()
    model_used = "local-nlp-parser"
    cost = 0.0

    if audio_path and audio_path.exists() and not text and os.environ.get("GEMINI_API_KEY"):
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
            audio_bytes = audio_path.read_bytes()
            resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=[
                    types.Part.from_bytes(data=audio_bytes, mime_type="audio/wav"),
                    "Transcribe this construction site-walk audio with [MM:SS] timestamps.",
                ],
            )
            text = resp.text.strip()
            model_used = "gemini-2.5-flash"
            cost = 0.0015
        except Exception:
            pass

    if not text:
        return [], model_used, cost

    # Split into timestamped segments if present, else by sentences
    segments: list[tuple[str, str]] = []
    matches = list(_TIMESTAMP_RE.finditer(text))
    if matches:
        for idx, m in enumerate(matches):
            ts = m.group(1)
            start = m.end()
            end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
            seg = text[start:end].strip()
            if seg:
                segments.append((ts, seg))
    else:
        for sentence in re.split(r"(?<=[.!?])\s+", text):
            if sentence.strip():
                segments.append(("00:00", sentence.strip()))

    decisions: list[ExtractedVoiceDecision] = []
    for ts, seg in segments:
        low = seg.lower()
        action = "note"
        if any(w in low for w in ("move", "relocate", "shift", "install")):
            action = "relocate_or_install"
        elif any(w in low for w in ("hold", "quarantine", "wait", "stop")):
            action = "hold"
        elif any(w in low for w in ("energize", "power on", "commission")):
            action = "energize"

        if "energize" in low and action == "relocate_or_install":
            action = "relocate_and_energize"

        sku_match = _SKU_RE.search(seg.upper())
        item_query = sku_match.group(1) if sku_match else None
        if not item_query:
            for keyword in ("panel b", "chiller", "switchboard", "busway", "crac"):
                if keyword in low:
                    item_query = keyword
                    break

        room_m = _ROOM_MOVE_RE.search(seg)
        from_room = room_m.group(1) if room_m and room_m.group(1) else None
        to_room = room_m.group(2) if room_m and room_m.group(2) else None
        if not to_room:
            single_room = re.search(r"\broom\s+([A-Za-z0-9-]+)\b", seg, re.IGNORECASE)
            if single_room:
                to_room = single_room.group(1)

        floor_m = _FLOOR_RE.search(seg)
        target_floor = int(floor_m.group(1)) if floor_m else None
        if target_floor is None and to_room and to_room.isdigit() and len(to_room) == 3:
            target_floor = int(to_room[0])

        date_m = _DATE_RE.search(seg)
        target_date = date_m.group(1) if date_m else None

        decisions.append(
            ExtractedVoiceDecision(
                timestamp=ts,
                action=action,
                item_query=item_query,
                from_room=from_room,
                to_room=to_room,
                target_floor=target_floor,
                target_date=target_date,
                raw_segment=seg,
            )
        )

    return decisions, model_used, cost
