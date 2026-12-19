"""Send Home Assistant state changes to PostHog."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    EVENT_HOMEASSISTANT_STOP,
    EVENT_STATE_CHANGED,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    Platform,
)
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_API_KEY,
    CONF_DOMAINS,
    CONF_ENTITIES,
    CONF_HOST,
    DOMAIN,
    FLAGS_POLL_SECONDS,
    FLUSH_INTERVAL_SECONDS,
)
from .events import build_event, home_distinct_id
from .flags import FlagState, fetch_flags
from .sender import PostHogSender

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]
IGNORED_STATES = {STATE_UNAVAILABLE, STATE_UNKNOWN}


class FlagsCoordinator(DataUpdateCoordinator[dict[str, FlagState]]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, distinct_id: str) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name="PostHog feature flags",
            update_interval=timedelta(seconds=FLAGS_POLL_SECONDS),
        )
        self._session = async_get_clientsession(hass)
        self._host = entry.data[CONF_HOST]
        self._api_key = entry.data[CONF_API_KEY]
        self._distinct_id = distinct_id

    async def _async_update_data(self) -> dict[str, FlagState]:
        try:
            return await fetch_flags(self._session, self._host, self._api_key, self._distinct_id, self.data or {})
        except Exception as err:
            raise UpdateFailed(f"Fetching feature flags failed: {err}") from err


@dataclass
class PostHogRuntime:
    sender: PostHogSender
    flags: FlagsCoordinator


type PostHogConfigEntry = ConfigEntry[PostHogRuntime]


async def async_setup_entry(hass: HomeAssistant, entry: PostHogConfigEntry) -> bool:
    home = hass.config.location_name
    sender = PostHogSender(async_get_clientsession(hass), entry.data[CONF_HOST], entry.data[CONF_API_KEY])
    flags = FlagsCoordinator(hass, entry, home_distinct_id(home))
    await flags.async_config_entry_first_refresh()
    entry.runtime_data = PostHogRuntime(sender=sender, flags=flags)

    entities = set(entry.options.get(CONF_ENTITIES, []))
    domains = set(entry.options.get(CONF_DOMAINS, []))
    entity_reg = er.async_get(hass)
    device_reg = dr.async_get(hass)
    area_reg = ar.async_get(hass)

    def area_name(entity_id: str) -> str | None:
        entry_ = entity_reg.async_get(entity_id)
        if entry_ is None:
            return None
        area_id = entry_.area_id
        if area_id is None and entry_.device_id:
            device = device_reg.async_get(entry_.device_id)
            area_id = device.area_id if device else None
        area = area_reg.async_get_area(area_id) if area_id else None
        return area.name if area else None

    @callback
    def on_state_changed(event: Event[EventStateChangedData]) -> None:
        entity_id = event.data["entity_id"]
        if entity_id not in entities and entity_id.split(".", 1)[0] not in domains:
            return
        new_state, old_state = event.data["new_state"], event.data["old_state"]
        if new_state is None or new_state.state in IGNORED_STATES:
            return
        if old_state is not None and old_state.state == new_state.state:
            return  # attribute-only change
        # Our own diagnostic sensors would feed back into the queue they report on.
        reg_entry = entity_reg.async_get(entity_id)
        if reg_entry is not None and reg_entry.platform == DOMAIN:
            return
        sender.enqueue(
            build_event(
                entity_id=entity_id,
                state=new_state.state,
                previous_state=old_state.state if old_state else None,
                attributes=dict(new_state.attributes),
                timestamp=new_state.last_changed.isoformat(),
                home=home,
                area=area_name(entity_id),
            )
        )

    async def flush(*_: object) -> None:
        await sender.flush()

    entry.async_on_unload(hass.bus.async_listen(EVENT_STATE_CHANGED, on_state_changed))
    entry.async_on_unload(async_track_time_interval(hass, flush, timedelta(seconds=FLUSH_INTERVAL_SECONDS)))
    entry.async_on_unload(hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, flush))
    entry.async_on_unload(entry.add_update_listener(_reload_on_options_change))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: PostHogConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.sender.flush()
    return unloaded


async def _reload_on_options_change(hass: HomeAssistant, entry: PostHogConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
