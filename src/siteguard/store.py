"""Project data store and privacy-safe audit logger."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"

_SYNTHETIC_ID_RE = re.compile(r"^[A-Z]{2,6}-[A-Z0-9-]{1,24}$")


def sanitize_actor_id(actor_id: str, fallback_prefix: str) -> str:
    """Enforce Track 02 privacy rule: allow only synthetic device/driver/crew IDs."""
    cleaned = actor_id.strip().upper()
    if _SYNTHETIC_ID_RE.match(cleaned):
        return cleaned
    return f"{fallback_prefix}-ANON"


class ProjectStore:
    """Loads disconnected construction project systems from JSON files."""

    def __init__(self, data_dir: Path | str | None = None) -> None:
        self.data_dir = Path(data_dir) if data_dir else DEFAULT_DATA_DIR
        self.audit_path = self.data_dir / "audit_log.jsonl"

    def _load(self, filename: str) -> dict[str, Any]:
        path = self.data_dir / filename
        if not path.exists():
            return {}
        return json.loads(path.read_text(encoding="utf-8"))

    @property
    def orders(self) -> list[dict[str, Any]]:
        return self._load("purchase_orders.json").get("orders", [])

    @property
    def drawings(self) -> list[dict[str, Any]]:
        return self._load("floorplan.json").get("drawings", [])

    @property
    def schedule_tasks(self) -> list[dict[str, Any]]:
        return self._load("schedule.json").get("tasks", [])

    @property
    def warehouse_items(self) -> list[dict[str, Any]]:
        return self._load("warehouse_log.json").get("items", [])

    @property
    def submittals(self) -> list[dict[str, Any]]:
        return self._load("submittals.json").get("substitutions", [])

    def find_submittal_by_substitute_sku(self, sku: str) -> dict[str, Any] | None:
        target = sku.strip().upper()
        for sub in self.submittals:
            if sub.get("substitute_sku", "").upper() == target:
                return sub
        return None

    @property
    def project_name(self) -> str:
        return self._load("purchase_orders.json").get("project", "Unknown Project")

    def find_po(self, po_id: str) -> dict[str, Any] | None:
        target = po_id.strip().upper()
        for po in self.orders:
            if po.get("po_id", "").upper() == target:
                return po
        return None

    def find_sku_in_orders(self, sku: str) -> list[tuple[dict[str, Any], dict[str, Any]]]:
        target = sku.strip().upper()
        matches: list[tuple[dict[str, Any], dict[str, Any]]] = []
        for po in self.orders:
            for line in po.get("lines", []):
                if line.get("sku", "").upper() == target:
                    matches.append((po, line))
        return matches

    def find_drawing_by_room(self, floor: int, room: str) -> dict[str, Any] | None:
        room_norm = str(room).strip().upper()
        for dwg in self.drawings:
            if int(dwg.get("floor", -1)) == int(floor) and str(dwg.get("room", "")).upper() == room_norm:
                return dwg
        return None

    def find_drawings_for_sku(self, sku: str) -> list[dict[str, Any]]:
        target = sku.strip().upper()
        return [
            dwg
            for dwg in self.drawings
            if target in [s.upper() for s in dwg.get("allowed_skus", [])]
        ]

    def find_schedule_for_room(self, floor: int | None, room: str) -> list[dict[str, Any]]:
        room_norm = str(room).strip().upper()
        results: list[dict[str, Any]] = []
        for task in self.schedule_tasks:
            same_room = str(task.get("room", "")).upper() == room_norm
            same_floor = floor is None or int(task.get("floor", -1)) == int(floor)
            if same_room and same_floor:
                results.append(task)
        return results

    def find_warehouse_items(self, query: str) -> list[dict[str, Any]]:
        q = query.strip().lower()
        results: list[dict[str, Any]] = []
        for item in self.warehouse_items:
            haystack = " ".join(
                str(item.get(k, ""))
                for k in ("sku", "po_id", "serial_number", "current_location", "last_seen_gate")
            ).lower()
            if q in haystack:
                results.append(item)
        return results

    def append_audit(self, tool_name: str, result_dict: dict[str, Any]) -> None:
        self.audit_path.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "tool": tool_name,
            **result_dict,
        }
        with self.audit_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")

    def read_audit_log(self, limit: int = 50) -> list[dict[str, Any]]:
        if not self.audit_path.exists():
            return []
        lines = self.audit_path.read_text(encoding="utf-8").splitlines()
        parsed = [json.loads(line) for line in lines if line.strip()]
        return parsed[-limit:]
