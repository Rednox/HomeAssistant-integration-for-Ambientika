"""A demonstration 'hub' that connects several devices.

References:
 - https://developers.home-assistant.io/docs/integration_fetching_data/#coordinated-single-api-poll-for-data-for-all-entities

"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import timedelta
import asyncio
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed

from homeassistant.helpers.update_coordinator import UpdateFailed, DataUpdateCoordinator


from .api import (
    AmbientikaApiClient,
    AmbientikaApiClientAuthenticationError,
    AmbientikaApiClientError,
    Failure,
    Success,
)
from .const import DOMAIN, LOGGER


class DeviceWrapper:
    """Wrapper to convert raw device dict to object with expected attributes."""

    def __init__(self, device_data: dict, api_client: AmbientikaApiClient):
        """Initialize device wrapper with API data and client reference."""
        self._data = device_data
        self._api_client = api_client
        self.current_status = None

    @property
    def serial_number(self) -> str:
        """Get device serial number."""
        return self._data.get("serialNumber", "")

    @property
    def name(self) -> str:
        """Get device display name."""
        return self._data.get("name", "Unknown Device")

    @property
    def role(self) -> str:
        """Get device role/function."""
        return self._data.get("role", "")

    @property
    def zone_index(self) -> int:
        """Get device zone index."""
        return self._data.get("zoneIndex", 0)

    @property
    def device_type(self) -> str:
        """Get device type classification."""
        return self._data.get("deviceType", "")

    @property
    def room_id(self) -> int:
        """Get device room identifier."""
        return self._data.get("roomId", 0)

    @property
    def house_id(self) -> int:
        """Get device house identifier."""
        return self._data.get("house_id", 0)

    @property
    def house_name(self) -> str:
        """Get device house name."""
        return self._data.get("house_name", "")

    async def status(self):
        """Get device status (returns Success/Failure pattern)."""
        try:
            status_data = await self._api_client.async_get_device_status(
                self.serial_number
            )
            if status_data:
                return Success(status_data)
            else:
                return Failure("No status data received")
        except Exception as e:
            return Failure(str(e))

    async def change_mode(self, mode_dict: dict):
        """Change device mode using the API client."""
        try:
            # Extract mode parameters from dictionary
            operating_mode = mode_dict.get("operating_mode")
            fan_speed = mode_dict.get("fan_speed")
            light_sensor_level = mode_dict.get("light_sensor_level")
            humidity_level = mode_dict.get("humidity_level")

            # Convert enum values to strings if needed
            if hasattr(operating_mode, "value"):
                operating_mode = operating_mode.value
            if hasattr(fan_speed, "value"):
                fan_speed = fan_speed.value
            if hasattr(light_sensor_level, "value"):
                light_sensor_level = light_sensor_level.value
            if hasattr(humidity_level, "value"):
                humidity_level = humidity_level.value

            # Call the API client's change mode method
            result = await self._api_client.async_change_device_mode(
                device_serial=self.serial_number,
                operating_mode=operating_mode,
                fan_speed=fan_speed,
                light_sensor_level=light_sensor_level,
                humidity_level=humidity_level,
            )

            if result is not None:
                return Success(result)
            else:
                return Failure("No result received from API")
        except Exception as e:
            return Failure(str(e))

    @property
    def api(self) -> AmbientikaApiClient:
        """Expose API client for legacy entity call-sites."""
        return self._api_client


class AmbientikaHub(DataUpdateCoordinator):
    """Connection Hub to all devices."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, config: Mapping[str, Any]) -> None:
        """Initialize the hub to manage all devices and the API facade."""
        self._hass_config = hass
        self._hass = hass
        self._credentials = {
            "username": config.get(CONF_USERNAME, ""),
            "password": config.get(CONF_PASSWORD, ""),
        }
        self.devices = []
        self.client = None
        self._rate_limit_lock = asyncio.Lock()
        self._last_update_time = 0
        self._cached_data = None
        self._min_time_between_updates = (
            15  # Reduced from 30 to 15 seconds for better responsiveness
        )

        super().__init__(
            hass=hass,
            logger=LOGGER,
            name=DOMAIN,
            update_interval=timedelta(
                minutes=1
            ),  # Reduced from 5 to 1 minute for better responsiveness
        )

    async def login(self) -> None:
        """Async loading of the devices."""

        self.client = AmbientikaApiClient(
            username=self._credentials["username"],
            password=self._credentials["password"],
        )

        # Get raw device data and wrap it
        raw_devices = await self.client.async_get_data()
        self.devices = [
            DeviceWrapper(device_data, self.client) for device_data in raw_devices
        ]

        LOGGER.debug(f"Loaded {len(self.devices)} devices with wrappers")

    def invalidate_cache(self) -> None:
        """Invalidate the cache to force a fresh data fetch on next update."""
        LOGGER.debug("Cache invalidated - forcing fresh data fetch on next update")
        self._cached_data = None
        self._last_update_time = 0

    async def _async_update_data(self):
        """Update data via library."""
        try:
            # Use a lock to prevent multiple simultaneous updates
            async with self._rate_limit_lock:
                current_time = self._hass.loop.time()
                time_since_last_update = current_time - self._last_update_time

                # If we have cached data and haven't waited long enough, return the cache
                if (
                    self._cached_data is not None
                    and time_since_last_update < self._min_time_between_updates
                ):
                    LOGGER.debug(
                        "Using cached data (%.2f seconds since last update)",
                        time_since_last_update,
                    )
                    return self._cached_data

                # Otherwise, fetch new data
                LOGGER.debug(
                    "HUB: Fetching data from Ambientika API with zone information."
                )

                # Get fresh device data and update wrappers
                raw_devices = await self.client.async_get_data()
                updated_devices = []

                for device_data in raw_devices:
                    device_wrapper = DeviceWrapper(device_data, self.client)

                    # Update device status
                    try:
                        LOGGER.debug(
                            f"Updating status for device {device_wrapper.serial_number}"
                        )
                        status = await device_wrapper.status()
                        if isinstance(status, Success):
                            # Store the current status in the device object
                            device_wrapper.current_status = status.unwrap()
                            LOGGER.debug(
                                f"Successfully updated device {device_wrapper.serial_number}"
                            )
                        elif isinstance(status, Failure):
                            LOGGER.warning(
                                f"Failed to get status for device {device_wrapper.serial_number}: {status.failure()}"
                            )
                        else:
                            LOGGER.warning(
                                f"Unexpected status result type for device {device_wrapper.serial_number}"
                            )
                    except Exception as e:
                        LOGGER.error(
                            f"Error updating device {device_wrapper.serial_number}: {str(e)}"
                        )

                    updated_devices.append(device_wrapper)

                LOGGER.debug(f"Update completed for {len(updated_devices)} devices")
                self._cached_data = updated_devices
                self._last_update_time = current_time
                return self._cached_data

        except AmbientikaApiClientAuthenticationError as exception:
            await self.client.close()  # Clean up the failed client
            self.client = None  # Force re-auth on next update
            self._cached_data = None  # Clear cache on auth error
            raise ConfigEntryAuthFailed(exception) from exception
        except AmbientikaApiClientError as exception:
            self._cached_data = None  # Clear cache on error
            raise UpdateFailed(exception) from exception

    async def async_unload(self):
        """Clean up resources when unloading the integration."""
        if self.client:
            await self.client.close()
            self.client = None
