#!/usr/bin/env python3
"""Test current device structure from hub."""

import asyncio
import json
import os
import sys

# Add the custom components path to import our API client
sys.path.insert(0, "/workspaces/HomeAssistant-integration-for-Ambientika")

from custom_components.ambientika.api import AmbientikaApiClient

# Import credentials helper
try:
    from debug.credentials_helper import get_credentials
except ImportError:
    # Fallback if credentials_helper is not available
    def get_credentials():
        username = os.getenv("AMBIENTIKA_USERNAME", "test@example.com")
        password = os.getenv("AMBIENTIKA_PASSWORD", "test_password")
        return username, password


class DeviceWrapper:
    """Wrapper to convert raw device dict to object with expected attributes."""

    def __init__(self, device_data: dict, api_client: AmbientikaApiClient):
        self._data = device_data
        self._api_client = api_client
        self.current_status = None

    @property
    def serial_number(self) -> str:
        return self._data.get("serialNumber", "")

    @property
    def name(self) -> str:
        return self._data.get("name", "Unknown Device")

    @property
    def role(self) -> str:
        return self._data.get("role", "")

    @property
    def zone_index(self) -> int:
        return self._data.get("zoneIndex", 0)

    @property
    def device_type(self) -> str:
        return self._data.get("deviceType", "")

    async def status(self):
        """Get device status (returns Success/Failure pattern)."""
        try:
            status_data = await self._api_client.async_get_device_status(
                self.serial_number
            )
            if status_data:
                from returns.result import Success

                return Success(status_data)
            else:
                from returns.result import Failure

                return Failure("No status data received")
        except Exception as e:
            from returns.result import Failure

            return Failure(str(e))


async def test_device_wrapper():
    """Test device wrapper with actual API."""

    # Get credentials from secure helper
    username, password = get_credentials()

    print(f"Testing device wrapper with username: {username}")

    client = AmbientikaApiClient(username, password)

    try:
        print("\n=== Testing API ===")
        auth_success = await client._authenticate()
        print(f"Authentication successful: {auth_success}")

        if not auth_success:
            return

        print("\n=== Testing updated async_get_data ===")
        devices = await client.async_get_data()
        print(f"Devices count: {len(devices)}")

        if devices:
            print("\n=== Testing device wrapper ===")
            wrapped_devices = []
            for device_data in devices:
                print(
                    f"\nRaw device data: {json.dumps(device_data, indent=2, default=str)}"
                )

                # Create wrapper
                device_wrapper = DeviceWrapper(device_data, client)
                wrapped_devices.append(device_wrapper)

                print("Wrapped device:")
                print(f"  Serial: {device_wrapper.serial_number}")
                print(f"  Name: {device_wrapper.name}")
                print(f"  Role: {device_wrapper.role}")
                print(f"  Zone: {device_wrapper.zone_index}")
                print(f"  Type: {device_wrapper.device_type}")

                # Test status method
                print("  Testing status method...")
                status_result = await device_wrapper.status()
                print(f"  Status result type: {type(status_result)}")
                if hasattr(status_result, "unwrap"):
                    try:
                        status_data = status_result.unwrap()
                        print(
                            f"  Status data keys: {list(status_data.keys()) if isinstance(status_data, dict) else type(status_data)}"
                        )

                        # Let's see all the actual values
                        print("  === Complete Status Data ===")
                        for key, value in status_data.items():
                            print(f"  {key}: {value} (type: {type(value).__name__})")

                        device_wrapper.current_status = status_data
                        print(f"  Temperature: {status_data.get('temperature')}")
                        print(f"  Humidity: {status_data.get('humidity')}")
                        print(f"  Air Quality: {status_data.get('airQuality')}")
                    except Exception as e:
                        print(f"  Status unwrap error: {e}")

                break  # Test only first device for now

    except Exception as e:
        print(f"Error during testing: {e}")
        import traceback

        traceback.print_exc()

    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(test_device_wrapper())
