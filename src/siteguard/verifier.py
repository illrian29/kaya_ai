"""Deterministic cross-system verification & clash detection engine."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from siteguard.models import SourceCitation, VerificationResult, VerificationStatus
from siteguard.perception import perceive_site_photo, perceive_site_walk
from siteguard.store import ProjectStore, sanitize_actor_id

CONFIDENCE_THRESHOLD = 80


class SiteGuardVerifier:
    """Verifies physical site observations against disconnected project records."""

    def __init__(self, store: ProjectStore | None = None) -> None:
        self.store = store or ProjectStore()

    def _finalize(
        self,
        tool_name: str,
        status: VerificationStatus,
        summary: str,
        recommended_action: str,
        confidence: int,
        sources: list[SourceCitation],
        findings: dict[str, Any],
        model_used: str,
        start_time: float,
        cost_usd: float,
        device_id: str,
        review_reason: str | None = None,
    ) -> VerificationResult:
        needs_human = confidence < CONFIDENCE_THRESHOLD or status == "HUMAN_REVIEW_REQUIRED"
        final_status: VerificationStatus = "HUMAN_REVIEW_REQUIRED" if needs_human and status == "PASS" else status
        if needs_human and not review_reason:
            review_reason = f"Confidence {confidence}% is below safety threshold ({CONFIDENCE_THRESHOLD}%)."

        latency_ms = max(1, int((time.perf_counter() - start_time) * 1000))
        result = VerificationResult(
            status=final_status,
            summary=summary,
            recommended_action=recommended_action,
            confidence=max(0, min(100, confidence)),
            needs_human_review=needs_human,
            review_reason=review_reason,
            sources=sources,
            findings=findings,
            model_used=model_used,
            latency_ms=latency_ms,
            estimated_cost_usd=cost_usd,
            device_id=device_id,
        )
        self.store.append_audit(tool_name, result.model_dump())
        return result

    def verify_delivery_photo(
        self,
        photo_path: str | Path,
        po_id: str | None = None,
        device_id: str = "DEV-CAM-01",
        driver_id: str = "DRV-01",
        observed_text: str | None = None,
        observed_count: int | None = None,
    ) -> VerificationResult:
        """Verify a gate delivery photo against purchase orders (quantity, SKU, damage)."""
        t0 = time.perf_counter()
        safe_device = sanitize_actor_id(device_id, "DEV")
        safe_driver = sanitize_actor_id(driver_id, "DRV")
        p_path = Path(photo_path)

        if not p_path.exists():
            return self._finalize(
                "verify_delivery_photo",
                "HUMAN_REVIEW_REQUIRED",
                f"Photo file not found: {p_path}",
                "Re-upload a valid site photo before signing off delivery.",
                0,
                [],
                {"error": "file_not_found"},
                "none",
                t0,
                0.0,
                safe_device,
                review_reason="Missing photo file.",
            )

        visual = perceive_site_photo(p_path, observed_text=observed_text, observed_count=observed_count)
        sources: list[SourceCitation] = [
            SourceCitation(
                system="photo",
                record_id=p_path.name,
                location=f"device:{safe_device}, driver:{safe_driver}",
                detail=f"clarity={visual.clarity_score}%, sku={visual.sku}, po={visual.po_id}, count={visual.observed_count}",
            )
        ]

        if visual.clarity_score < 60:
            return self._finalize(
                "verify_delivery_photo",
                "HUMAN_REVIEW_REQUIRED",
                "Delivery tag or items are too blurry/unreadable to verify safely.",
                "HOLD gate sign-off and ask a receiving clerk to retake a clear photo.",
                visual.clarity_score,
                sources,
                {"visual": visual.model_dump()},
                visual.model_used,
                t0,
                visual.estimated_cost_usd,
                safe_device,
                review_reason="Low image clarity or unreadable label; refusing to guess.",
            )

        target_po_id = (po_id or visual.po_id or "").strip()
        po = self.store.find_po(target_po_id) if target_po_id else None
        if not po:
            return self._finalize(
                "verify_delivery_photo",
                "HUMAN_REVIEW_REQUIRED",
                f"Purchase order '{target_po_id or 'UNKNOWN'}' could not be matched in project records.",
                "HOLD delivery at gate and ask procurement coordinator to verify PO number.",
                40,
                sources,
                {"visual": visual.model_dump(), "matched_po": None},
                visual.model_used,
                t0,
                visual.estimated_cost_usd,
                safe_device,
                review_reason="Unmatched PO ID.",
            )

        lines = po.get("lines", [])
        matched_line = None
        if visual.sku:
            for line in lines:
                if line.get("sku", "").upper() == visual.sku.upper():
                    matched_line = line
                    break
        elif len(lines) == 1:
            matched_line = lines[0]

        if not matched_line:
            return self._finalize(
                "verify_delivery_photo",
                "FAIL_MISMATCH",
                f"Observed SKU '{visual.sku}' does not match any line on {po['po_id']}.",
                f"REJECT/QUARANTINE delivery at {po['delivery_gate']}; notify vendor {po['vendor_name']}.",
                90,
                sources,
                {"po_id": po["po_id"], "observed_sku": visual.sku},
                visual.model_used,
                t0,
                visual.estimated_cost_usd,
                safe_device,
            )

        sources.append(
            SourceCitation(
                system="purchase_orders",
                record_id=po["po_id"],
                location=f"line {matched_line['line']}",
                detail=f"Ordered {matched_line['ordered_qty']} {matched_line['unit']} of {matched_line['sku']} (expected gate {po['delivery_gate']})",
            )
        )

        ordered_qty = int(matched_line["ordered_qty"])
        if visual.damage_detected:
            return self._finalize(
                "verify_delivery_photo",
                "FAIL_MISMATCH",
                f"Visible physical damage detected on {matched_line['sku']} for {po['po_id']}.",
                "DO NOT SIGN clean receipt. Photograph damage and move to HOLD-QUARANTINE.",
                90,
                sources,
                {"ordered_qty": ordered_qty, "observed_count": visual.observed_count, "damage_detected": True},
                visual.model_used,
                t0,
                visual.estimated_cost_usd,
                safe_device,
            )

        if visual.observed_count is None:
            return self._finalize(
                "verify_delivery_photo",
                "HUMAN_REVIEW_REQUIRED",
                f"Matched {matched_line['sku']} on {po['po_id']}, but unit count could not be read from photo.",
                "Ask gate clerk to confirm physical box/unit count manually.",
                65,
                sources,
                {"ordered_qty": ordered_qty, "observed_count": None},
                visual.model_used,
                t0,
                visual.estimated_cost_usd,
                safe_device,
                review_reason="Missing item count in visual observation.",
            )

        if visual.observed_count < ordered_qty:
            shortage = ordered_qty - visual.observed_count
            return self._finalize(
                "verify_delivery_photo",
                "FAIL_SHORTAGE",
                f"SHORTAGE on {po['po_id']}: ordered {ordered_qty} {matched_line['unit']}(s) of {matched_line['sku']}, only {visual.observed_count} observed (missing {shortage}).",
                f"Sign PARTIAL RECEIPT ONLY ({visual.observed_count}/{ordered_qty}), move to HOLD-QUARANTINE, and alert Amber to chase {po['vendor_name']} for {shortage} missing {matched_line['unit']}(s).",
                94,
                sources,
                {"ordered_qty": ordered_qty, "observed_count": visual.observed_count, "shortage": shortage},
                visual.model_used,
                t0,
                visual.estimated_cost_usd,
                safe_device,
            )

        return self._finalize(
            "verify_delivery_photo",
            "PASS",
            f"Delivery verified: {visual.observed_count}/{ordered_qty} {matched_line['unit']}(s) of {matched_line['sku']} match {po['po_id']}.",
            f"Approve gate receipt and route to Floor {matched_line['target_floor']}, Room {matched_line['target_room']}.",
            95,
            sources,
            {"ordered_qty": ordered_qty, "observed_count": visual.observed_count, "sku": matched_line["sku"]},
            visual.model_used,
            t0,
            visual.estimated_cost_usd,
            safe_device,
        )

    def verify_installation_spot(
        self,
        photo_path: str | Path,
        current_floor: int,
        current_room: str,
        device_id: str = "DEV-CAM-01",
        crew_id: str = "CREW-01",
        observed_text: str | None = None,
    ) -> VerificationResult:
        """Verify whether equipment in a photo belongs in the crew's current floor/room."""
        t0 = time.perf_counter()
        safe_device = sanitize_actor_id(device_id, "DEV")
        safe_crew = sanitize_actor_id(crew_id, "CREW")
        p_path = Path(photo_path)

        if not p_path.exists():
            return self._finalize(
                "verify_installation_spot",
                "HUMAN_REVIEW_REQUIRED",
                f"Photo file not found: {p_path}",
                "Capture equipment nameplate photo before bolting/installing.",
                0,
                [],
                {"error": "file_not_found"},
                "none",
                t0,
                0.0,
                safe_device,
                review_reason="Missing photo file.",
            )

        visual = perceive_site_photo(p_path, observed_text=observed_text)
        sources: list[SourceCitation] = [
            SourceCitation(
                system="photo",
                record_id=p_path.name,
                location=f"Floor {current_floor} Room {current_room} ({safe_device}, {safe_crew})",
                detail=f"clarity={visual.clarity_score}%, sku={visual.sku}, serial={visual.serial_number}, po={visual.po_id}",
            )
        ]

        if visual.clarity_score < 60 or not visual.sku:
            return self._finalize(
                "verify_installation_spot",
                "HUMAN_REVIEW_REQUIRED",
                "Equipment nameplate is blurry or SKU could not be read reliably.",
                "STOP installation and retake a clear close-up photo of the nameplate.",
                min(visual.clarity_score, 45),
                sources,
                {"visual": visual.model_dump()},
                visual.model_used,
                t0,
                visual.estimated_cost_usd,
                safe_device,
                review_reason="Unreadable equipment nameplate; refusing to guess.",
            )

        po_matches = self.store.find_sku_in_orders(visual.sku)
        if not po_matches:
            return self._finalize(
                "verify_installation_spot",
                "HUMAN_REVIEW_REQUIRED",
                f"SKU '{visual.sku}' is not found in project purchase orders.",
                "STOP installation and escalate to Project Engineer.",
                35,
                sources,
                {"sku": visual.sku},
                visual.model_used,
                t0,
                visual.estimated_cost_usd,
                safe_device,
                review_reason="SKU not present in purchase_orders.json.",
            )

        po, line = po_matches[0]
        sources.append(
            SourceCitation(
                system="purchase_orders",
                record_id=po["po_id"],
                location=f"line {line['line']}",
                detail=f"{line['sku']} assigned to Floor {line['target_floor']}, Room {line['target_room']}",
            )
        )

        current_dwg = self.store.find_drawing_by_room(current_floor, current_room)
        if current_dwg:
            sources.append(
                SourceCitation(
                    system="floorplan",
                    record_id=current_dwg["drawing_id"],
                    location=f"Floor {current_dwg['floor']} Room {current_dwg['room']} ({current_dwg['zone_name']})",
                    detail=f"Allowed SKUs: {current_dwg['allowed_skus']}; notes: {current_dwg['notes']}",
                )
            )

        target_dwgs = self.store.find_drawings_for_sku(visual.sku)
        for td in target_dwgs:
            if not current_dwg or td["room"] != current_dwg["room"] or td["floor"] != current_dwg["floor"]:
                sources.append(
                    SourceCitation(
                        system="floorplan",
                        record_id=td["drawing_id"],
                        location=f"Floor {td['floor']} Room {td['room']} ({td['zone_name']})",
                        detail=f"Designated spot for {visual.sku}: {td['notes']}",
                    )
                )

        allowed_here = current_dwg is not None and visual.sku.upper() in [s.upper() for s in current_dwg.get("allowed_skus", [])]
        matches_po_spot = int(line["target_floor"]) == int(current_floor) and str(line["target_room"]).upper() == str(current_room).upper()

        if not allowed_here or not matches_po_spot:
            return self._finalize(
                "verify_installation_spot",
                "FAIL_MISMATCH",
                f"STOP INSTALLATION! {visual.sku} (SN: {visual.serial_number or 'N/A'}) is at Floor {current_floor}, Room {current_room}, but belongs on Floor {line['target_floor']}, Room {line['target_room']}.",
                f"DO NOT BOLT IN. Rig and move {visual.sku} to Floor {line['target_floor']}, Room {line['target_room']} per {po['po_id']} line {line['line']}.",
                97,
                sources,
                {
                    "sku": visual.sku,
                    "serial_number": visual.serial_number,
                    "current_spot": {"floor": current_floor, "room": current_room},
                    "expected_spot": {"floor": line["target_floor"], "room": line["target_room"]},
                },
                visual.model_used,
                t0,
                visual.estimated_cost_usd,
                safe_device,
            )

        return self._finalize(
            "verify_installation_spot",
            "PASS",
            f"VERIFIED: {visual.sku} (SN: {visual.serial_number or 'N/A'}) is in the correct spot (Floor {current_floor}, Room {current_room}).",
            "Cleared for mechanical/electrical installation.",
            98,
            sources,
            {"sku": visual.sku, "floor": current_floor, "room": current_room},
            visual.model_used,
            t0,
            visual.estimated_cost_usd,
            safe_device,
        )

    def analyze_site_walk_decision(
        self,
        transcript: str,
        device_id: str = "DEV-MIC-01",
        crew_id: str = "CREW-MEP-01",
        audio_path: str | Path | None = None,
    ) -> VerificationResult:
        """Extract verbal site-walk decisions and detect clashes with drawings/schedule."""
        t0 = time.perf_counter()
        safe_device = sanitize_actor_id(device_id, "DEV")
        safe_crew = sanitize_actor_id(crew_id, "CREW")
        a_path = Path(audio_path) if audio_path else None

        decisions, model_used, cost = perceive_site_walk(transcript, audio_path=a_path)
        if not decisions:
            return self._finalize(
                "analyze_site_walk_decision",
                "HUMAN_REVIEW_REQUIRED",
                "No actionable decisions could be extracted from the site-walk recording/transcript.",
                "Ask the field engineer to clarify the instruction.",
                30,
                [],
                {"decisions": []},
                model_used,
                t0,
                cost,
                safe_device,
                review_reason="Empty or ambiguous site-walk input.",
            )

        sources: list[SourceCitation] = []
        clashes: list[dict[str, Any]] = []
        logged_decisions: list[dict[str, Any]] = []

        for dec in decisions:
            sources.append(
                SourceCitation(
                    system="audio_transcript",
                    record_id=a_path.name if a_path else f"WALK-{safe_device}",
                    location=f"@{dec.timestamp} ({safe_crew})",
                    detail=dec.raw_segment,
                )
            )
            dec_dict = dec.model_dump()
            logged_decisions.append(dec_dict)

            if dec.to_room:
                dwg = self.store.find_drawing_by_room(dec.target_floor or int(dec.to_room[0]) if dec.to_room.isdigit() else 0, dec.to_room)
                if dwg:
                    sources.append(
                        SourceCitation(
                            system="floorplan",
                            record_id=dwg["drawing_id"],
                            location=f"Floor {dwg['floor']} Room {dwg['room']}",
                            detail=f"power_ready={dwg['power_ready']}, allowed_skus={dwg['allowed_skus']}, notes={dwg['notes']}",
                        )
                    )
                    if dec.item_query and dec.item_query.upper() not in [s.upper() for s in dwg.get("allowed_skus", [])]:
                        if "-" in dec.item_query:
                            clashes.append(
                                {
                                    "timestamp": dec.timestamp,
                                    "type": "DRAWING_SKU_CLASH",
                                    "message": f"{dec.item_query} is NOT approved for Floor {dwg['floor']} Room {dwg['room']} ({dwg['drawing_id']}).",
                                }
                            )
                    if not dwg.get("power_ready", True) and "energize" in dec.action:
                        clashes.append(
                            {
                                "timestamp": dec.timestamp,
                                "type": "POWER_NOT_READY",
                                "message": f"Cannot energize in Room {dec.to_room}: {dwg['notes']}",
                            }
                        )

                sched_tasks = self.store.find_schedule_for_room(dec.target_floor, dec.to_room)
                for task in sched_tasks:
                    sources.append(
                        SourceCitation(
                            system="schedule",
                            record_id=task["task_id"],
                            location=f"row {task['row']} (Floor {task['floor']} Room {task['room']})",
                            detail=f"status={task['status']}, ready_date={task['ready_date']}, activity={task['activity']}",
                        )
                    )
                    if task.get("status") != "READY":
                        clashes.append(
                            {
                                "timestamp": dec.timestamp,
                                "type": "SCHEDULE_CLASH",
                                "message": f"Room {dec.to_room} ({task['task_id']}) is NOT_READY until {task['ready_date']}: {task.get('blocking_reason', '')}",
                            }
                        )

        if clashes:
            return self._finalize(
                "analyze_site_walk_decision",
                "FAIL_CLASH",
                f"Logged {len(logged_decisions)} site-walk decision(s) and caught {len(clashes)} clash(es) against drawings/schedule.",
                "HOLD conflicting field change and alert Project Manager + MEP Lead before executing.",
                93,
                sources,
                {"decisions": logged_decisions, "clashes": clashes},
                model_used,
                t0,
                cost,
                safe_device,
            )

        return self._finalize(
            "analyze_site_walk_decision",
            "PASS",
            f"Logged {len(logged_decisions)} site-walk decision(s) with no drawing or schedule clashes.",
            "Sync logged decisions to project task board.",
            90,
            sources,
            {"decisions": logged_decisions, "clashes": []},
            model_used,
            t0,
            cost,
            safe_device,
        )

    def locate_and_route_material(
        self,
        query: str,
        device_id: str = "DEV-TERM-01",
    ) -> VerificationResult:
        """Locate staged material on site and return exact routing destination."""
        t0 = time.perf_counter()
        safe_device = sanitize_actor_id(device_id, "DEV")
        matches = self.store.find_warehouse_items(query)

        if not matches:
            return self._finalize(
                "locate_and_route_material",
                "HUMAN_REVIEW_REQUIRED",
                f"No material matching '{query}' found in warehouse or gate logs.",
                "Check physical quarantine bay or ask receiving lead.",
                25,
                [],
                {"query": query, "matches": []},
                "deterministic-lookup",
                t0,
                0.0,
                safe_device,
                review_reason="Item not found in warehouse_log.json.",
            )

        sources: list[SourceCitation] = []
        routes: list[dict[str, Any]] = []
        for item in matches:
            sources.append(
                SourceCitation(
                    system="warehouse_log",
                    record_id=item["po_id"],
                    location=f"{item['current_location']} (photo:{item['last_photo']} @ {item['last_seen_at']})",
                    detail=f"qty={item['qty_on_hand']}, sku={item['sku']}, sn={item.get('serial_number')}, driver={item['driver_id']}",
                )
            )
            po_matches = self.store.find_sku_in_orders(item["sku"])
            dest = None
            if po_matches:
                po, line = po_matches[0]
                dest = {"floor": line["target_floor"], "room": line["target_room"], "po_id": po["po_id"]}
                sources.append(
                    SourceCitation(
                        system="purchase_orders",
                        record_id=po["po_id"],
                        location=f"line {line['line']}",
                        detail=f"Final destination: Floor {line['target_floor']}, Room {line['target_room']}",
                    )
                )
            routes.append({"item": item, "destination": dest})

        primary = routes[0]
        dest_str = (
            f"Floor {primary['destination']['floor']}, Room {primary['destination']['room']}"
            if primary["destination"]
            else "Unknown destination"
        )
        return self._finalize(
            "locate_and_route_material",
            "PASS",
            f"Found {primary['item']['sku']} (qty {primary['item']['qty_on_hand']}) at {primary['item']['current_location']}. Route to {dest_str}.",
            f"Dispatch forklift/rigging crew from {primary['item']['current_location']} to {dest_str}.",
            96,
            sources,
            {"routes": routes},
            "deterministic-lookup",
            t0,
            0.0,
            safe_device,
        )

    def verify_substitution_and_clearance(
        self,
        photo_path: str | Path,
        current_floor: int,
        current_room: str,
        device_id: str = "DEV-CAM-04",
        crew_id: str = "CREW-MEP-01",
        observed_text: str | None = None,
    ) -> VerificationResult:
        """Verify an equipment substitution against Approved-as-Noted submittals and room clearance."""
        t0 = time.perf_counter()
        safe_device = sanitize_actor_id(device_id, "DEV")
        safe_crew = sanitize_actor_id(crew_id, "CREW")
        p_path = Path(photo_path)

        if not p_path.exists():
            return self._finalize(
                "verify_substitution_and_clearance",
                "HUMAN_REVIEW_REQUIRED",
                f"Photo file not found: {p_path}",
                "Capture substitute nameplate photo before installation.",
                0,
                [],
                {"error": "file_not_found"},
                "none",
                t0,
                0.0,
                safe_device,
                review_reason="Missing photo file.",
            )

        visual = perceive_site_photo(p_path, observed_text=observed_text)
        sources: list[SourceCitation] = [
            SourceCitation(
                system="photo",
                record_id=p_path.name,
                location=f"Floor {current_floor} Room {current_room} ({safe_device}, {safe_crew})",
                detail=f"clarity={visual.clarity_score}%, sku={visual.sku}, serial={visual.serial_number}, po={visual.po_id}",
            )
        ]

        if visual.clarity_score < 60 or not visual.sku:
            return self._finalize(
                "verify_substitution_and_clearance",
                "HUMAN_REVIEW_REQUIRED",
                "Substitute unit nameplate is blurry or SKU could not be read.",
                "STOP installation and retake a clear close-up photo.",
                min(visual.clarity_score, 45),
                sources,
                {"visual": visual.model_dump()},
                visual.model_used,
                t0,
                visual.estimated_cost_usd,
                safe_device,
                review_reason="Unreadable nameplate; refusing to guess.",
            )

        sub = self.store.find_submittal_by_substitute_sku(visual.sku)
        if not sub:
            return self._finalize(
                "verify_substitution_and_clearance",
                "FAIL_MISMATCH",
                f"UNAPPROVED SUBSTITUTION: '{visual.sku}' has no approved submittal in submittals.json.",
                "STOP installation immediately and escalate to Procurement & MEP Engineer.",
                92,
                sources,
                {"sku": visual.sku, "approved_submittal": None},
                visual.model_used,
                t0,
                visual.estimated_cost_usd,
                safe_device,
            )

        sources.append(
            SourceCitation(
                system="submittals",
                record_id=sub["submittal_id"],
                location=f"stamp={sub['stamp']} ({sub['po_id']})",
                detail=f"Replaces {sub['original_sku']} -> {sub['substitute_sku']}; {sub['condition_note']}",
            )
        )

        dwg = self.store.find_drawing_by_room(current_floor, current_room)
        if not dwg:
            return self._finalize(
                "verify_substitution_and_clearance",
                "HUMAN_REVIEW_REQUIRED",
                f"Room {current_floor}-{current_room} not found in floorplan.json.",
                "Verify room number with Site Engineer before installing substitute.",
                50,
                sources,
                {"submittal": sub},
                visual.model_used,
                t0,
                visual.estimated_cost_usd,
                safe_device,
                review_reason="Room not found in floorplan.",
            )

        room_clearance = int(dwg.get("front_clearance_mm", 0))
        req_clearance = int(sub.get("required_front_clearance_mm", 0))
        sources.append(
            SourceCitation(
                system="floorplan",
                record_id=dwg["drawing_id"],
                location=f"Floor {dwg['floor']} Room {dwg['room']} ({dwg['zone_name']})",
                detail=f"front_clearance_mm={room_clearance}mm; {dwg['notes']}",
            )
        )

        if room_clearance < req_clearance:
            return self._finalize(
                "verify_substitution_and_clearance",
                "FAIL_CLASH",
                f"STOP! {visual.sku} is approved on {sub['submittal_id']} ({sub['stamp']}), BUT requires {req_clearance}mm front clearance and Room {current_room} only has {room_clearance}mm.",
                f"DO NOT BOLT IN. Room {current_room} fails Commissioning coil-pull clearance by {req_clearance - room_clearance}mm—escalate to Amber & MEP Lead.",
                96,
                sources,
                {
                    "submittal_id": sub["submittal_id"],
                    "required_front_clearance_mm": req_clearance,
                    "room_front_clearance_mm": room_clearance,
                    "shortfall_mm": req_clearance - room_clearance,
                },
                visual.model_used,
                t0,
                visual.estimated_cost_usd,
                safe_device,
            )

        return self._finalize(
            "verify_substitution_and_clearance",
            "PASS",
            f"VERIFIED: Approved substitute {visual.sku} ({sub['submittal_id']}) meets {req_clearance}mm clearance in Room {current_room} ({room_clearance}mm available).",
            "Cleared for installation per Approved-as-Noted conditions.",
            96,
            sources,
            {"submittal_id": sub["submittal_id"], "room_front_clearance_mm": room_clearance},
            visual.model_used,
            t0,
            visual.estimated_cost_usd,
            safe_device,
        )
