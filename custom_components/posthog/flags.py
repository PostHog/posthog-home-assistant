"""Fetch and parse PostHog feature flags for the home. No HA imports."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

import aiohttp


@dataclass(frozen=True)
class FlagState:
    key: str
    enabled: bool
    variant: str | None
    payload: Any
    description: str | None


def _decode_payload(payload: Any) -> Any:
    # Payloads usually arrive as a JSON-encoded string.
    if isinstance(payload, str):
        try:
            return json.loads(payload)
        except ValueError:
            return payload
    return payload


def parse_flags(body: dict[str, Any], previous: dict[str, FlagState]) -> dict[str, FlagState]:
    flags: dict[str, FlagState] = {}
    for key, details in (body.get("flags") or {}).items():
        if details.get("failed"):
            continue
        metadata = details.get("metadata") or {}
        flags[key] = FlagState(
            key=key,
            enabled=bool(details.get("enabled")),
            variant=details.get("variant"),
            payload=_decode_payload(metadata.get("payload")),
            description=metadata.get("description"),
        )
    if body.get("errorsWhileComputingFlags"):
        # A partial answer: keep the last known value of flags that are missing or failed.
        return {**previous, **flags}
    return flags


async def fetch_flags(
    session: aiohttp.ClientSession,
    host: str,
    api_key: str,
    distinct_id: str,
    previous: dict[str, FlagState],
) -> dict[str, FlagState]:
    async with session.post(
        f"{host.rstrip('/')}/flags/?v=2",
        json={"api_key": api_key, "distinct_id": distinct_id, "geoip_disable": True},
        timeout=aiohttp.ClientTimeout(total=15),
    ) as resp:
        resp.raise_for_status()
        body = await resp.json()
    return parse_flags(body, previous)
