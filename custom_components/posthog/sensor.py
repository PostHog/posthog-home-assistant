"""Diagnostic sensors: how many events were sent, are queued, and failed."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import SensorEntity, SensorEntityDescription, SensorStateClass
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import PostHogConfigEntry
from .const import DOMAIN
from .sender import PostHogSender


@dataclass(frozen=True, kw_only=True)
class PostHogSensorDescription(SensorEntityDescription):
    value: Callable[[PostHogSender], int]


SENSORS = (
    PostHogSensorDescription(key="events_sent", translation_key="events_sent", state_class=SensorStateClass.TOTAL_INCREASING, value=lambda s: s.sent),
    PostHogSensorDescription(key="events_queued", translation_key="events_queued", state_class=SensorStateClass.MEASUREMENT, value=lambda s: s.queued),
    PostHogSensorDescription(key="send_failures", translation_key="send_failures", state_class=SensorStateClass.TOTAL_INCREASING, value=lambda s: s.failures),
    PostHogSensorDescription(key="events_dropped", translation_key="events_dropped", state_class=SensorStateClass.TOTAL_INCREASING, value=lambda s: s.dropped),
)


async def async_setup_entry(hass: HomeAssistant, entry: PostHogConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    async_add_entities(PostHogSensor(entry, description) for description in SENSORS)


class PostHogSensor(SensorEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, entry: PostHogConfigEntry, description: PostHogSensorDescription) -> None:
        self.entity_description = description
        self._sender = entry.runtime_data.sender
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="PostHog",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def native_value(self) -> int:
        return self.entity_description.value(self._sender)

    @property
    def extra_state_attributes(self) -> dict[str, str] | None:
        if self.entity_description.key == "send_failures" and self._sender.last_error:
            return {"last_error": self._sender.last_error}
        return None

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._sender.add_listener(self.async_write_ha_state))
