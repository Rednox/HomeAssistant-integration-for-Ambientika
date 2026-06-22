"""API client for Ambientika devices using direct HTTP requests.

This module provides a modern async API client for Ambientika air purifiers,
replacing the outdated ambientika_py library. Uses direct HTTP calls based on
the official API specification.
"""

from __future__ import annotations

import aiohttp
import logging
from datetime import datetime, timedelta, UTC
from typing import Any

from .const import DEFAULT_HOST

LOGGER = logging.getLogger(__name__)

API_BASE_URL = "https://app.ambientika.eu:4521"


class Success:
    """Lightweight success result for legacy compatibility."""

    def __init__(self, value: Any) -> None:
        """Store success value."""
        self._value = value

    def unwrap(self) -> Any:
        """Return wrapped success value."""
        return self._value


class Failure:
    """Lightweight failure result for legacy compatibility."""

    def __init__(self, error: Any) -> None:
        """Store failure value."""
        self._error = error

    def failure(self) -> Any:
        """Return wrapped failure value."""
        return self._error


# Exception classes
class AmbientikaApiClientError(Exception):
    """Base exception for Ambientika API client errors."""

    pass


class AmbientikaApiClientAuthenticationError(AmbientikaApiClientError):
    """Authentication error for Ambientika API client."""

    pass


class AmbientikaApiClientCommunicationError(AmbientikaApiClientError):
    """Communication error for Ambientika API client."""

    pass


class AmbientikaApiClient:
    """Unified API Client using direct HTTP calls.

    This is the main API client that should be used throughout the integration.
    It makes direct HTTP calls to the Ambientika API without external dependencies.
    """

    def __init__(self, username: str, password: str, host: str = DEFAULT_HOST) -> None:
        """Create an instance of the API."""
        self._username = username
        self._password = password
        self._host = host
        # Compatibility aliases for legacy call-sites.
        self._api = self
        self._api_client = self

        # Authentication state
        self._token: str | None = None
        self._token_expires: datetime | None = None
        self._session: aiohttp.ClientSession | None = None

        # Cache for houses and devices
        self._houses_cache: list[dict] = []
        self._devices_cache: list[dict] = []

    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session."""
        if self._session is None or self._session.closed:
            timeout = aiohttp.ClientTimeout(total=30)
            connector = aiohttp.TCPConnector(ssl=False)
            self._session = aiohttp.ClientSession(timeout=timeout, connector=connector)
        return self._session

    async def close(self) -> None:
        """Close the HTTP session."""
        if self._session and not self._session.closed:
            await self._session.close()

    async def _ensure_authenticated(self) -> bool:
        """Ensure we have a valid authentication token."""
        # Check if token is still valid (with 1 hour buffer)
        if (
            self._token
            and self._token_expires
            and self._token_expires > datetime.now(UTC) + timedelta(hours=1)
        ):
            return True

        return await self._authenticate()

    async def _authenticate(self) -> bool:
        """Authenticate with the Ambientika API.

        Returns:
            True if authentication successful, False otherwise

        """
        session = await self._get_session()

        auth_url = f"{API_BASE_URL}/Users/authenticate"
        auth_payload = {"Username": self._username, "Password": self._password}

        headers = {"Content-Type": "application/json", "Accept": "application/json"}

        try:
            async with session.post(
                auth_url, json=auth_payload, headers=headers
            ) as response:
                if response.status == 200:
                    auth_data = await response.json()
                    self._token = auth_data.get("jwtToken")

                    # Parse expiry date
                    expires_str = auth_data.get("expiresAt")
                    if expires_str:
                        self._token_expires = datetime.fromisoformat(
                            expires_str.replace("Z", "+00:00")
                        )

                    if self._token:
                        LOGGER.info(
                            "Authentication successful for user: %s",
                            auth_data.get("completeName", self._username),
                        )
                        return True
                    else:
                        LOGGER.error("Authentication response missing jwtToken")
                        return False
                else:
                    response_text = await response.text()
                    LOGGER.error(
                        "Authentication failed: %s - %s", response.status, response_text
                    )
                    return False

        except Exception as e:
            LOGGER.error("Authentication error: %s", str(e))
            return False

    async def _make_authenticated_request(
        self,
        method: str,
        endpoint: str,
        params: dict[str, Any] | None = None,
        json_data: dict[str, Any] | None = None,
    ) -> dict[str, Any] | list[dict[str, Any]] | None:
        """Make an authenticated HTTP request."""
        if not await self._ensure_authenticated():
            LOGGER.error("Failed to authenticate for request: %s", endpoint)
            return None

        session = await self._get_session()
        url = f"{API_BASE_URL}/{endpoint.lstrip('/')}"

        headers = {
            "Authorization": f"Bearer {self._token}",
            "Accept": "application/json",
        }

        if json_data:
            headers["Content-Type"] = "application/json"

        try:
            async with session.request(
                method, url, headers=headers, params=params, json=json_data
            ) as response:
                if response.status == 200:
                    # Check if response has JSON content
                    content_type = response.headers.get("content-type", "").lower()
                    if "application/json" in content_type:
                        return await response.json()
                    else:
                        # Some endpoints return success without JSON content
                        response_text = await response.text()
                        LOGGER.debug(
                            "API request successful but no JSON content: %s %s - content-type: %s, response: %s",
                            method,
                            endpoint,
                            content_type,
                            response_text[:100] if response_text else "empty",
                        )
                        # Return a success indicator for non-JSON responses
                        return {"success": True, "response_text": response_text}
                else:
                    response_text = await response.text()
                    LOGGER.error(
                        "API request failed: %s %s - %s: %s",
                        method,
                        endpoint,
                        response.status,
                        response_text,
                    )
                    return None

        except Exception as e:
            LOGGER.error("API request error: %s %s - %s", method, endpoint, str(e))
            return None

    # Public API Methods

    async def async_get_houses(self) -> list[dict]:
        """Get the houses."""
        try:
            houses = await self._make_authenticated_request("GET", "House/houses")
            if houses:
                self._houses_cache = houses
                LOGGER.debug("Retrieved %d houses", len(houses))
                return houses
            else:
                LOGGER.warning("No houses found or API error")
                return []
        except Exception as e:
            LOGGER.error("Error fetching houses: %s", str(e))
            raise AmbientikaApiClientError(f"Failed to fetch houses: {e}") from e

    async def async_get_devices(self, house_id: int | None = None) -> list[dict]:
        """Get the devices for a house."""
        try:
            # If no house_id provided, use the first house
            if house_id is None:
                if not self._houses_cache:
                    await self.async_get_houses()
                if self._houses_cache:
                    house_id = self._houses_cache[0]["id"]
                else:
                    LOGGER.error("No houses available to get devices from")
                    return []

            devices = await self._make_authenticated_request(
                "GET", "House/house-devices", params={"houseId": house_id}
            )
            if devices:
                self._devices_cache = devices
                LOGGER.debug(
                    "Retrieved %d devices for house %s", len(devices), house_id
                )
                return devices
            else:
                LOGGER.warning("No devices found for house %s", house_id)
                return []
        except Exception as e:
            LOGGER.error("Error fetching devices for house %s: %s", house_id, str(e))
            raise AmbientikaApiClientError(f"Failed to fetch devices: {e}") from e

    async def async_get_data(self) -> list[dict[str, Any]]:
        """Get all devices from the API.

        The devices are flattened. Meaning, the information about rooms and houses is not made available to hass.
        Updated to use the new API structure where devices are fetched separately.
        """
        try:
            LOGGER.debug("Fetching houses from API.")
            houses = await self._make_authenticated_request("GET", "House/houses")

            if not houses:
                LOGGER.warning("No houses found in the response")
                return []

            LOGGER.debug(f"Found {len(houses)} houses")

            # Collect all devices from all houses using the new API structure
            all_devices = []
            for house in houses:
                if not house:
                    continue

                house_id = house.get("id")
                house_name = house.get("name", "Unknown")
                LOGGER.debug(f"Processing house: {house_name} (ID: {house_id})")

                # The new API structure has rooms: null, so we fetch devices directly
                if house_id:
                    house_devices = await self.async_get_devices(house_id)
                    if house_devices:
                        LOGGER.debug(
                            f"Found {len(house_devices)} devices in house {house_name}"
                        )
                        # Enrich devices with house information
                        for device in house_devices:
                            if device:
                                device["house_id"] = house_id
                                device["house_name"] = house_name
                                all_devices.append(device)
                    else:
                        LOGGER.debug(f"No devices found in house {house_name}")

            LOGGER.debug(f"Total devices found: {len(all_devices)}")
            return all_devices

        except Exception as e:
            if "authentication" in str(e).lower() or "401" in str(e):
                LOGGER.error(f"Authentication error: {e}")
                raise AmbientikaApiClientAuthenticationError(str(e))
            else:
                LOGGER.error(f"API error: {e}")
                raise AmbientikaApiClientError(str(e))

    async def async_get_device_status(
        self, device_serial: str
    ) -> dict[str, Any] | None:
        """Get individual device status with signal strength data."""
        try:
            LOGGER.debug(f"Fetching individual device status for {device_serial}")
            status_data = await self._make_authenticated_request(
                "GET",
                "Device/device-status",
                params={"deviceSerialNumber": device_serial},
            )
            if status_data:
                LOGGER.debug(
                    f"Individual device status for {device_serial}: {list(status_data.keys()) if isinstance(status_data, dict) else type(status_data)}"
                )
            return status_data
        except Exception as e:
            LOGGER.warning(f"Failed to fetch device status for {device_serial}: {e}")
            return None

    async def async_change_device_mode(
        self,
        device_serial: str,
        operating_mode: str,
        fan_speed: str | None = None,
        light_sensor_level: str | None = None,
        humidity_level: str | None = None,
    ) -> dict[str, Any] | None:
        """Change device operating mode and settings."""
        try:
            LOGGER.debug(f"Changing device mode for {device_serial}: {operating_mode}")

            payload = {"deviceSerialNumber": device_serial}
            if operating_mode:
                payload["operatingMode"] = operating_mode
            if fan_speed:
                payload["fanSpeed"] = fan_speed
            if light_sensor_level:
                payload["lightSensorLevel"] = light_sensor_level
            if humidity_level:
                payload["humidityLevel"] = humidity_level

            LOGGER.debug(f"Sending payload to change-mode: {payload}")

            result = await self._make_authenticated_request(
                "POST", "Device/change-mode", json_data=payload
            )

            # Check if the result indicates success
            if result and (isinstance(result, dict) and result.get("success")):
                LOGGER.debug(f"Device mode change successful for {device_serial}")
                return result
            elif result:
                LOGGER.debug(f"Device mode change result for {device_serial}: {result}")
                return result
            else:
                LOGGER.warning(f"No response from change-mode API for {device_serial}")
                return None

        except Exception as e:
            LOGGER.error(f"Failed to change device mode for {device_serial}: {e}")
            return None

    async def async_reset_filter(self, device_serial: str) -> dict[str, Any] | None:
        """Reset filter status for a device."""
        try:
            return await self._make_authenticated_request(
                "GET",
                "Device/reset-filter",
                params={"deviceSerialNumber": device_serial},
            )
        except Exception as e:
            LOGGER.error(f"Failed to reset filter for {device_serial}: {e}")
            return None

    # Legacy compatibility methods for existing code that might still use these
    async def _ensure_client(self):
        """Ensure client is ready - compatibility method."""
        return True

    async def async_close(self):
        """Legacy close method - compatibility."""
        await self.close()

    async def houses(self):
        """Legacy houses API returning Success/Failure result."""
        houses = await self.async_get_houses()
        if houses:
            return Success(houses)
        return Failure("No houses found")

    async def get_houses(self) -> list[dict]:
        """Legacy helper returning raw houses list."""
        return await self.async_get_houses()

    # Additional compatibility methods
    async def get(self, endpoint: str, params: dict | None = None):
        """Make a GET request - compatibility method."""
        LOGGER.debug("Generic GET request to %s with params %s", endpoint, params)

        if (
            endpoint == "Device/device-status"
            and params
            and "deviceSerialNumber" in params
        ):
            status = await self.async_get_device_status(params["deviceSerialNumber"])
            return Success(status) if status is not None else Failure("No status data")

        if (
            endpoint in {"Device/reset-filter", "device/reset-filter"}
            and params
            and "deviceSerialNumber" in params
        ):
            result = await self.async_reset_filter(params["deviceSerialNumber"])
            return Success(result) if result is not None else Failure("Reset failed")

        result = await self._make_authenticated_request("GET", endpoint, params=params)
        return (
            Success(result)
            if result is not None
            else Failure(f"GET request failed for endpoint: {endpoint}")
        )

    async def post(self, endpoint: str, data: dict | None = None):
        """Make a POST request - compatibility method."""
        LOGGER.debug("Generic POST request to %s with data %s", endpoint, data)

        if endpoint == "Device/change-mode" and data:
            result = await self.async_change_device_mode(
                data.get("deviceSerialNumber"),
                data.get("operatingMode"),
                data.get("fanSpeed"),
                data.get("humidityLevel"),
            )
            return (
                Success(result)
                if result is not None
                else Failure("Device/change-mode request failed")
            )

        result = await self._make_authenticated_request(
            "POST",
            endpoint,
            json_data=data,
        )
        return (
            Success(result)
            if result is not None
            else Failure(f"POST request failed for endpoint: {endpoint}")
        )

    async def put(self, endpoint: str, data: dict | None = None):
        """Make a PUT request - compatibility method."""
        LOGGER.debug("Generic PUT request to %s with data %s", endpoint, data)
        result = await self._make_authenticated_request(
            "PUT",
            endpoint,
            json_data=data,
        )
        return (
            Success(result)
            if result is not None
            else Failure(f"PUT request failed for endpoint: {endpoint}")
        )
