"""Gree Button Entity for Home Assistant."""

from collections.abc import Callable
import logging
from typing import override

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .aiogree.api import DeviceType
from .aiogree.device import GreeDevice
from .const import GATTR_RESET_FILTER
from .coordinator import GreeConfigEntry, GreeCoordinator
from .entity import GreeEntity, GreeEntityDescription
from .platform_helpers import supported_descriptions

_LOGGER = logging.getLogger(__name__)


class GreeButtonDescription(
    GreeEntityDescription, ButtonEntityDescription, frozen_or_thawed=True
):
    """Description of a Gree button."""

    press_func: Callable[[GreeDevice], None]


BUTTON_TYPES: list[GreeButtonDescription] = [
    GreeButtonDescription(
        key=GATTR_RESET_FILTER,
        translation_key=GATTR_RESET_FILTER,
        device_filter=lambda device: device.device_type is DeviceType.DEHUMIDIFIER,
        entity_category=EntityCategory.CONFIG,
        press_func=lambda device: device.reset_filter(),
        auto_device_support=True,
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GreeConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up buttons from a config entry."""

    _LOGGER.debug("Setting up Button Entities")

    entities: list[GreeButton] = []

    for coordinator in entry.runtime_data.values():
        descriptions = supported_descriptions(
            BUTTON_TYPES,
            coordinator.device,
            coordinator.device_config,
        )

        _LOGGER.debug(
            "Adding Button Entities for device '%s': %s",
            coordinator.device.mac_address,
            [d.key for d in descriptions],
        )

        entities.extend(
            [
                GreeButton(description, coordinator, coordinator.check_availability)
                for description in descriptions
            ]
        )

    async_add_entities(entities)


class GreeButton(GreeEntity, ButtonEntity):
    """Defines a Gree button entity."""

    entity_description: GreeButtonDescription

    def __init__(
        self,
        description: GreeButtonDescription,
        coordinator: GreeCoordinator,
        check_availability: bool = True,
    ) -> None:
        """Initialize the button."""
        super().__init__(
            description,
            coordinator,
            restore_state=False,
            check_availability=check_availability,
        )

        self.entity_description = description  # pyright: ignore[reportIncompatibleVariableOverride]
        _LOGGER.debug(
            "Initialized button: %s (check_availability=%s)",
            self.unique_id,
            self.check_availability,
        )

    @override
    async def async_press(self) -> None:
        """Send the command behind the button."""
        _LOGGER.debug(
            "async_press(%s, %s)", self.device.unique_id, self.entity_description.key
        )

        self.entity_description.press_func(self.device)

        await self.coordinator.push_device_status()

        # notify coordinator listeners of state change so that dependent entities are updated immediately
        self.coordinator.async_update_listeners()

        await self.coordinator.async_request_refresh()
