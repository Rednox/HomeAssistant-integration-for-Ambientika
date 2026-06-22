"""Regression tests for Ambientika stabilization fixes.

These tests are intentionally isolated from Home Assistant runtime imports by
stubbing required modules before loading target integration modules.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
import importlib.util
import pathlib
import sys
import types


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
CUSTOM_COMPONENT_ROOT = REPO_ROOT / "custom_components" / "ambientika"


def _stub_homeassistant_modules() -> None:
    """Install lightweight Home Assistant stubs required by tested modules."""
    if "homeassistant" in sys.modules:
        return

    if "aiohttp" not in sys.modules:
        aiohttp_mod = types.ModuleType("aiohttp")

        class _ClientTimeout:
            def __init__(self, *args, **kwargs) -> None:
                self.args = args
                self.kwargs = kwargs

        class _TCPConnector:
            def __init__(self, *args, **kwargs) -> None:
                self.args = args
                self.kwargs = kwargs

        class _ClientSession:
            def __init__(self, *args, **kwargs) -> None:
                self.closed = False

            async def close(self) -> None:
                self.closed = True

        aiohttp_mod.ClientTimeout = _ClientTimeout
        aiohttp_mod.TCPConnector = _TCPConnector
        aiohttp_mod.ClientSession = _ClientSession
        sys.modules["aiohttp"] = aiohttp_mod

    homeassistant_pkg = types.ModuleType("homeassistant")
    homeassistant_pkg.__path__ = []

    core_mod = types.ModuleType("homeassistant.core")
    core_mod.HomeAssistant = object

    helpers_mod = types.ModuleType("homeassistant.helpers")
    helpers_mod.__path__ = []

    class _AreaRegistry:
        def __init__(self) -> None:
            self.areas = {}

        def async_create(self, *args, **kwargs):
            return types.SimpleNamespace(id="area-1", floor_id=kwargs.get("floor_id"))

        def async_update(self, *args, **kwargs):
            return None

    area_registry_mod = types.ModuleType("homeassistant.helpers.area_registry")
    area_registry_mod.async_get = lambda _hass: _AreaRegistry()

    class _DeviceRegistry:
        def async_get_device(self, *args, **kwargs):
            return None

        def async_update_device(self, *args, **kwargs):
            return None

    device_registry_mod = types.ModuleType("homeassistant.helpers.device_registry")
    device_registry_mod.async_get = lambda _hass: _DeviceRegistry()

    class _FloorRegistry:
        def __init__(self) -> None:
            self.floors = {}

        def async_create(self, *args, **kwargs):
            return types.SimpleNamespace(floor_id="floor-1", name=kwargs.get("name"))

    floor_registry_mod = types.ModuleType("homeassistant.helpers.floor_registry")
    floor_registry_mod.async_get = lambda _hass: _FloorRegistry()

    entity_mod = types.ModuleType("homeassistant.helpers.entity")

    class _Entity:
        def __init__(self, *args, **kwargs) -> None:
            pass

    entity_mod.Entity = _Entity
    entity_mod.EntityCategory = type("EntityCategory", (), {"DIAGNOSTIC": "diagnostic"})

    update_coordinator_mod = types.ModuleType(
        "homeassistant.helpers.update_coordinator"
    )

    class _CoordinatorEntity:
        def __init__(self, *args, **kwargs) -> None:
            pass

    update_coordinator_mod.CoordinatorEntity = _CoordinatorEntity

    event_mod = types.ModuleType("homeassistant.helpers.event")
    event_mod.async_track_time_interval = lambda *_args, **_kwargs: None

    sensor_mod = types.ModuleType("homeassistant.components.sensor")
    sensor_mod.SensorEntity = type("SensorEntity", (), {})

    sensor_const_mod = types.ModuleType("homeassistant.components.sensor.const")
    sensor_const_mod.SensorDeviceClass = type(
        "SensorDeviceClass",
        (),
        {
            "TEMPERATURE": "temperature",
            "HUMIDITY": "humidity",
            "ENUM": "enum",
            "SIGNAL_STRENGTH": "signal_strength",
        },
    )

    config_entries_mod = types.ModuleType("homeassistant.config_entries")
    config_entries_mod.ConfigEntry = type("ConfigEntry", (), {})

    entity_platform_mod = types.ModuleType("homeassistant.helpers.entity_platform")
    entity_platform_mod.AddEntitiesCallback = object

    util_mod = types.ModuleType("homeassistant.util")
    util_mod.__path__ = []

    dt_mod = types.ModuleType("homeassistant.util.dt")
    dt_mod.utcnow = lambda: datetime.now(UTC)

    sys.modules["homeassistant"] = homeassistant_pkg
    sys.modules["homeassistant.core"] = core_mod
    sys.modules["homeassistant.helpers"] = helpers_mod
    sys.modules["homeassistant.helpers.area_registry"] = area_registry_mod
    sys.modules["homeassistant.helpers.device_registry"] = device_registry_mod
    sys.modules["homeassistant.helpers.floor_registry"] = floor_registry_mod
    sys.modules["homeassistant.helpers.entity"] = entity_mod
    sys.modules["homeassistant.helpers.update_coordinator"] = update_coordinator_mod
    sys.modules["homeassistant.helpers.event"] = event_mod
    sys.modules["homeassistant.components.sensor"] = sensor_mod
    sys.modules["homeassistant.components.sensor.const"] = sensor_const_mod
    sys.modules["homeassistant.config_entries"] = config_entries_mod
    sys.modules["homeassistant.helpers.entity_platform"] = entity_platform_mod
    sys.modules["homeassistant.util"] = util_mod
    sys.modules["homeassistant.util.dt"] = dt_mod


def _load_module(module_name: str, module_path: pathlib.Path):
    """Load a module by path under its package-like module name."""
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load spec for {module_name}")

    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _ensure_ambientika_modules_loaded() -> None:
    """Prepare package namespace and load modules under test."""
    if "custom_components.ambientika.api" in sys.modules:
        return

    _stub_homeassistant_modules()

    custom_components_pkg = types.ModuleType("custom_components")
    custom_components_pkg.__path__ = []
    ambientika_pkg = types.ModuleType("custom_components.ambientika")
    ambientika_pkg.__path__ = [str(CUSTOM_COMPONENT_ROOT)]

    sys.modules.setdefault("custom_components", custom_components_pkg)
    sys.modules["custom_components.ambientika"] = ambientika_pkg

    _load_module(
        "custom_components.ambientika.const", CUSTOM_COMPONENT_ROOT / "const.py"
    )

    hub_stub = types.ModuleType("custom_components.ambientika.hub")
    hub_stub.AmbientikaHub = type("AmbientikaHub", (), {})
    sys.modules["custom_components.ambientika.hub"] = hub_stub

    _load_module("custom_components.ambientika.api", CUSTOM_COMPONENT_ROOT / "api.py")
    _load_module(
        "custom_components.ambientika.management",
        CUSTOM_COMPONENT_ROOT / "management.py",
    )
    _load_module(
        "custom_components.ambientika.sensor", CUSTOM_COMPONENT_ROOT / "sensor.py"
    )
    _load_module(
        "custom_components.ambientika.zone_sync", CUSTOM_COMPONENT_ROOT / "zone_sync.py"
    )


def test_api_expiry_comparison_uses_aware_utc() -> None:
    """Token validity should be compared with timezone-aware UTC datetimes."""
    _ensure_ambientika_modules_loaded()
    api_mod = sys.modules["custom_components.ambientika.api"]

    client = api_mod.AmbientikaApiClient("user", "pass")
    client._token = "jwt"
    client._token_expires = datetime.now(UTC) + timedelta(hours=2)

    calls: list[bool] = []

    async def fake_authenticate() -> bool:
        calls.append(True)
        return False

    client._authenticate = fake_authenticate  # type: ignore[assignment]

    import asyncio

    result = asyncio.run(client._ensure_authenticated())

    assert result is True
    assert calls == []


def test_management_setup_adds_only_management_entities() -> None:
    """Management setup should not register per-device diagnostic duplicates."""
    _ensure_ambientika_modules_loaded()
    management_mod = sys.modules["custom_components.ambientika.management"]

    class _Device:
        def __init__(self, serial: str) -> None:
            self.serial_number = serial
            self.name = f"Device-{serial}"

    class _Hub:
        def __init__(self) -> None:
            self.devices = [_Device("one"), _Device("two")]

    class _Entry:
        def __init__(self) -> None:
            self.entry_id = "entry-1"
            self.data = {}

    class _Hass:
        def __init__(self, hub) -> None:
            self.data = {"ambientika": {"entry-1": hub}}

    captured = []

    def _add_entities(entities):
        captured.extend(entities)

    import asyncio

    hub = _Hub()
    hass = _Hass(hub)
    entry = _Entry()

    asyncio.run(management_mod.async_setup_entry(hass, entry, _add_entities))

    unique_ids = {getattr(entity, "_attr_unique_id", None) for entity in captured}

    assert unique_ids == {"ambientika_management", "ambientika_zone_management"}


def test_sensor_setup_registers_unique_entities_once() -> None:
    """Full sensor setup should not emit duplicate unique IDs."""
    _ensure_ambientika_modules_loaded()
    sensor_mod = sys.modules["custom_components.ambientika.sensor"]

    class _Device:
        def __init__(self, serial: str, house_id: int) -> None:
            self.serial_number = serial
            self.name = f"Device-{serial}"
            self.zone_index = 1
            self.room_id = 101
            self.house_id = house_id
            self.current_status = {
                "temperature": 20,
                "humidity": 40,
                "air_quality": 2,
                "filter_status": 1,
                "signal_strength": -55,
            }

    class _Hub:
        def __init__(self) -> None:
            self.devices = [_Device("one", 7), _Device("two", 7)]
            self.data = self.devices
            self.zone_data = [
                {
                    "id": 7,
                    "name": "House 7",
                    "zones": None,
                    "rooms": [{"id": 101, "name": "Room A", "devices": None}],
                }
            ]
            self._zone_data = self.zone_data

    class _Entry:
        def __init__(self) -> None:
            self.entry_id = "entry-1"
            self.data = {}

    class _Hass:
        def __init__(self, hub) -> None:
            self.data = {"ambientika": {"entry-1": hub}}

    captured = []

    def _add_entities(entities):
        captured.extend(entities)

    import asyncio

    asyncio.run(sensor_mod.async_setup_entry(_Hass(_Hub()), _Entry(), _add_entities))

    unique_ids = [getattr(entity, "_attr_unique_id", None) for entity in captured]

    assert len(unique_ids) == len(set(unique_ids))


def test_zone_sync_handles_malformed_lists_without_crashing() -> None:
    """Zone mapping build should tolerate missing zones and room payloads."""
    _ensure_ambientika_modules_loaded()
    zone_sync_mod = sys.modules["custom_components.ambientika.zone_sync"]

    class _AreaRegistry:
        areas = {}

    class _DeviceRegistry:
        def async_get_device(self, identifiers=None):
            return None

    class _FloorRegistry:
        floors = {}

    class _Hub:
        def __init__(self) -> None:
            self.devices = []
            self.zone_data = [
                {
                    "id": 42,
                    "name": "Malformed House",
                    "zones": None,
                    "rooms": [
                        {
                            "id": 11,
                            "name": "Room A",
                            "devices": [{"zoneIndex": 0}],
                        }
                    ],
                }
            ]
            self._zone_data = self.zone_data

    class _Hass:
        pass

    zone_sync = zone_sync_mod.AmbientikaZoneSync(_Hass(), _Hub(), {})
    zone_sync.area_registry = _AreaRegistry()
    zone_sync.device_registry = _DeviceRegistry()
    zone_sync.floor_registry = _FloorRegistry()

    import asyncio

    asyncio.run(zone_sync._build_zone_mappings())

    assert "room_11" in zone_sync._zone_mappings
    room_mapping = zone_sync._zone_mappings["room_11"]
    assert room_mapping.ambientika_room_names == ["Room A"]


def test_periodic_sync_normalizes_naive_last_sync_timestamp() -> None:
    """Periodic sync should tolerate a naïve last sync timestamp."""
    _ensure_ambientika_modules_loaded()
    zone_sync_mod = sys.modules["custom_components.ambientika.zone_sync"]

    class _Hub:
        def __init__(self) -> None:
            self.devices = []
            self.zone_data = []
            self._zone_data = []

    class _Hass:
        pass

    zone_sync = zone_sync_mod.AmbientikaZoneSync(_Hass(), _Hub(), {})
    zone_sync._last_full_sync = (
        datetime.now(UTC) - timedelta(hours=25)
    ).replace(tzinfo=None)

    called = []

    async def _fake_sync() -> dict[str, str]:
        called.append(True)
        return {"status": "success"}

    zone_sync.async_sync_zones = _fake_sync  # type: ignore[assignment]

    import asyncio

    asyncio.run(zone_sync._periodic_sync(datetime.now(UTC)))

    assert called == [True]
