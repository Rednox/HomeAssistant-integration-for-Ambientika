#!/usr/bin/env python3
"""Test script to examine actual API response structure."""

import asyncio
import json
import os
from pathlib import Path
import sys

# Add the custom components path to import our API client
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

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


async def test_api_responses():
    """Test and examine API responses."""

    # Get credentials from secure helper
    username, password = get_credentials()

    print(f"Testing API with username: {username}")

    client = AmbientikaApiClient(username, password)

    try:
        print("\n=== Testing Authentication ===")
        auth_success = await client._authenticate()
        print(f"Authentication successful: {auth_success}")

        if not auth_success:
            print("Authentication failed - stopping tests")
            return

        print(f"Token: {client._token[:20]}..." if client._token else "No token")
        print(f"Token expires: {client._token_expires}")

        print("\n=== Testing Houses API ===")
        houses = await client.async_get_houses()
        print(f"Houses count: {len(houses)}")
        print("Houses structure:")
        for i, house in enumerate(houses):
            print(f"\nHouse {i + 1}:")
            print(
                f"  Raw house keys: {list(house.keys()) if isinstance(house, dict) else type(house)}"
            )
            print(f"  House data: {json.dumps(house, indent=2, default=str)}")

            # Check for rooms
            rooms = house.get("rooms") if isinstance(house, dict) else None
            print(f"  Rooms type: {type(rooms)}")
            print(f"  Rooms value: {rooms}")

            if rooms:
                print(f"  Rooms count: {len(rooms)}")
                for j, room in enumerate(rooms):
                    print(f"    Room {j + 1}: {room}")

        print("\n=== Testing Device Status API ===")
        # Try to get device status if we have any devices
        if houses:
            house_id = houses[0].get("id") if isinstance(houses[0], dict) else None
            if house_id:
                print(f"Testing devices for house ID: {house_id}")
                devices = await client.async_get_devices(house_id)
                print(f"Devices count: {len(devices)}")
                if devices:
                    for i, device in enumerate(devices[:2]):  # Show first 2 devices
                        print(f"\nDevice {i + 1}:")
                        print(
                            f"  Device keys: {list(device.keys()) if isinstance(device, dict) else type(device)}"
                        )
                        print(
                            f"  Device data: {json.dumps(device, indent=2, default=str)}"
                        )

                        # Test individual device status if we have a serial
                        serial = (
                            device.get("serialNumber")
                            if isinstance(device, dict)
                            else None
                        )
                        if serial:
                            print(f"  Testing individual status for serial: {serial}")
                            status = await client.async_get_device_status(serial)
                            if status:
                                print(
                                    f"  Status keys: {list(status.keys()) if isinstance(status, dict) else type(status)}"
                                )
                                print(
                                    f"  Status data: {json.dumps(status, indent=2, default=str)}"
                                )

        print("\n=== Testing Legacy async_get_data ===")
        data = await client.async_get_data()
        print(f"Legacy data count: {len(data)}")
        if data:
            print("First device from legacy method:")
            print(
                f"  Keys: {list(data[0].keys()) if isinstance(data[0], dict) else type(data[0])}"
            )
            print(f"  Data: {json.dumps(data[0], indent=2, default=str)}")

    except Exception as e:
        print(f"Error during testing: {e}")
        import traceback

        traceback.print_exc()

    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(test_api_responses())
