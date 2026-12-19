"""Turn a Home Assistant state change into a PostHog event. No HA imports."""

from __future__ import annotations

import math
from typing import Any

from .const import EVENT_NAME


def _as_number(state: str) -> float | None:
    try:
        value = float(state)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def home_distinct_id(home: str) -> str:
    return f"home_assistant:{home}"


def build_event(
    *,
    entity_id: str,
    state: str,
    previous_state: str | None,
    attributes: dict[str, Any],
    timestamp: str,
    home: str,
    area: str | None,
) -> dict[str, Any]:
    return {
        "event": EVENT_NAME,
        "distinct_id": home_distinct_id(home),
        "timestamp": timestamp,
        "properties": {
            "entity_id": entity_id,
            "domain": entity_id.split(".", 1)[0],
            "name": attributes.get("friendly_name", entity_id),
            "state": state,
            "value": _as_number(state),
            "previous_state": previous_state,
            "unit": attributes.get("unit_of_measurement"),
            "device_class": attributes.get("device_class"),
            "area": area,
            "home": home,
            "$process_person_profile": False,
            "$geoip_disable": True,
            "$lib": "home-assistant-posthog",
        },
    }
