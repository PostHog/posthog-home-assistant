"""One binary sensor per PostHog feature flag, evaluated for the home."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import FlagsCoordinator, PostHogConfigEntry
from .const import DOMAIN


async def async_setup_entry(hass: HomeAssistant, entry: PostHogConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    coordinator = entry.runtime_data.flags
    known: set[str] = set()

    @callback
    def add_new_flags() -> None:
        new = [key for key in (coordinator.data or {}) if key not in known]
        known.update(new)
        async_add_entities(FeatureFlagSensor(entry, coordinator, key) for key in new)

    add_new_flags()
    entry.async_on_unload(coordinator.async_add_listener(add_new_flags))


class FeatureFlagSensor(CoordinatorEntity[FlagsCoordinator], BinarySensorEntity):
    _attr_has_entity_name = True

    def __init__(self, entry: PostHogConfigEntry, coordinator: FlagsCoordinator, key: str) -> None:
        super().__init__(coordinator)
        self._key = key
        self._attr_name = f"Flag {key}"
        self._attr_unique_id = f"{entry.entry_id}_flag_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="PostHog",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def available(self) -> bool:
        # A flag deleted in PostHog turns unavailable rather than silently off.
        return super().available and self._key in (self.coordinator.data or {})

    @property
    def is_on(self) -> bool | None:
        flag = (self.coordinator.data or {}).get(self._key)
        return flag.enabled if flag else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        flag = (self.coordinator.data or {}).get(self._key)
        if flag is None:
            return None
        return {"variant": flag.variant, "payload": flag.payload, "description": flag.description}
