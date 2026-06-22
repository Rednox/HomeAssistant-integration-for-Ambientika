# Ambientika for Home Assistant

A comprehensive Home Assistant integration for Ambientika air quality management systems, providing full control and monitoring of your Ambientika devices with advanced zone management capabilities.

## Features

### Core Functionality

- **Device Control**: Complete control of Ambientika devices including fan speed, operating modes, humidity levels, and light sensor settings
- **Real-time Monitoring**: Live sensor data for temperature, humidity, air quality, and filter status
- **Zone Management**: Advanced multi-zone support with master/slave device relationships
- **Area/Floor Synchronization**: Automatic synchronization between Ambientika zones and Home Assistant areas/floors

### Platforms Supported

| Platform        | Description                                   | Features                           |
| --------------- | --------------------------------------------- | ---------------------------------- |
| `sensor`        | Temperature, humidity, air quality monitoring | Zone-aware master data consumption |
| `binary_sensor` | Alarm states (night, humidity)                | Zone-based alarm management        |
| `select`        | Device settings and zone master selection     | Only available for master devices  |
| `button`        | Filter reset functionality                    | Available for all devices          |
| `switch`        | Management and synchronization controls       | Zone sync configuration            |
| `management`    | Diagnostic and zone management sensors        | Comprehensive system monitoring    |

## Architecture

### High-Level System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    Home Assistant                               │
│  ┌───────────────┐  ┌─────────────────┐  ┌─────────────────┐   │
│  │ Ambientika    │  │ Zone Sync       │  │ Management      │   │
│  │ Integration   │  │ Manager         │  │ Components      │   │
│  │               │  │                 │  │                 │   │
│  │ ┌───────────┐ │  │ ┌─────────────┐ │  │ ┌─────────────┐ │   │
│  │ │   Hub     │ │  │ │Area/Floor   │ │  │ │Diagnostics  │ │   │
│  │ │Coordinator│ │  │ │Sync         │ │  │ │& Controls   │ │   │
│  │ └───────────┘ │  │ └─────────────┘ │  │ └─────────────┘ │   │
│  │               │  │                 │  │                 │   │
│  │ ┌───────────┐ │  │ ┌─────────────┐ │  │ ┌─────────────┐ │   │
│  │ │Device     │ │  │ │Zone Master  │ │  │ │Zone Status  │ │   │
│  │ │Entities   │ │  │ │Selection    │ │  │ │Monitoring   │ │   │
│  │ └───────────┘ │  │ └─────────────┘ │  │ └─────────────┘ │   │
│  └───────────────┘  └─────────────────┘  └─────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│                 Ambientika Cloud API                           │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐ │
│  │    Devices      │  │     Houses      │  │     Zones       │ │
│  │   Management    │  │   Management    │  │   Management    │ │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

### Zone-Aware Master Data Consumption

The integration implements sophisticated zone management where slave devices automatically consume master device data from their respective zones:

#### Zone Architecture

```
Zone 0 (Ground Floor)          Zone 1 (Upper Floor)
┌─────────────────────┐       ┌─────────────────────┐
│ Device A (Master)   │       │ Device C (Master)   │
│ - Controls zone     │       │ - Controls zone     │
│ - Sets parameters   │       │ - Sets parameters   │
│                     │       │                     │
│ Device B (Slave)    │       │ Device D (Slave)    │
│ - Shows A's data    │       │ - Shows C's data    │
│ - Follows A's mode  │       │ - Follows C's mode  │
└─────────────────────┘       └─────────────────────┘
```

#### Key Zone Features

1. **Master Device Control**: Only master devices expose select entities for configuration
2. **Slave Device Data**: Slave devices display their zone master's settings and status
3. **Zone Independence**: Each zone operates independently with its own master/slave hierarchy
4. **Dynamic Master Assignment**: Zone master roles can be changed through dedicated select entities

### API Integration

#### Device Role Management

The integration uses the official Ambientika API endpoint `/Device/apply-config` for managing device roles:

```python
# Zone role consistency ensures both rooms and zones arrays have matching roles
POST /Device/apply-config
{
  "id": "house_id",
  "name": "House Name",
  "rooms": [
    {
      "devices": [
        {"serialNumber": "xxx", "role": "Master"},
        {"serialNumber": "yyy", "role": "SlaveOppositeMaster"}
      ]
    }
  ],
  "zones": [
    {
      "rooms": [
        {
          "devices": [
            {"serialNumber": "xxx", "role": "Master"},
            {"serialNumber": "yyy", "role": "SlaveOppositeMaster"}
          ]
        }
      ]
    }
  ]
}
```

### Entity Structure

#### Core Device Entities (per device)

- **Sensors**: Temperature, Humidity, Air Quality, Filter Status
- **State Sensors**: Light Sensor Level, Fan Speed, Operating Mode, Humidity Level (zone-aware)
- **Binary Sensors**: Night Alarm, Humidity Alarm
- **Button**: Filter Reset

#### Zone-Specific Entities (master devices only)

- **Select Entities**: Light Sensor Level, Fan Speed, Operating Mode, Humidity Level
- **Zone Master Select**: Device role management per zone

#### Management Entities (integration-wide)

- **Management Sensors**: Sync Management, Zone Management
- **Diagnostic Sensors**: Device Role, Zone Index, Configuration, Zone Master Device Name per device; Zone Configuration Summary per house
- **Switches**: Sync Zones to Floors, Sync Rooms to Areas
- **Zone Sync Sensor**: Synchronization status and control

### Configuration Flow

The integration supports two-step configuration:

1. **Authentication**: Username/password for Ambientika account
2. **Zone Synchronization**: Configure how zones sync with Home Assistant
   - Sync Zones to Floors: Create HA floors for Ambientika zones
   - Sync Rooms to Areas: Create HA areas for Ambientika rooms

### Zone Synchronization

#### Bi-directional Sync Features

- **Floor Creation**: Ambientika zones → Home Assistant floors
- **Area Creation**: Ambientika rooms → Home Assistant areas
- **Device Assignment**: Automatic device-to-area assignment
- **Conflict Resolution**: Handles naming conflicts and missing entities
- **Periodic Sync**: Automatic synchronization every 15 minutes

#### Sync Logic

```
Ambientika Structure        Home Assistant Structure
┌─────────────────┐        ┌─────────────────┐
│ House           │   →    │ Floor           │
│ ├── Zone 0      │   →    │ ├── Areas       │
│ │   ├── Room A  │   →    │ │   ├── Room A  │
│ │   └── Room B  │   →    │ │   └── Room B  │
│ └── Zone 1      │   →    │ └── Areas       │
│     ├── Room C  │   →    │     ├── Room C  │
│     └── Room D  │   →    │     └── Room D  │
└─────────────────┘        └─────────────────┘
```

## Installation

[![Open your Home Assistant instance and open the repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg?style=flat-square)](https://my.home-assistant.io/redirect/hacs_repository/?owner=ambientika&repository=HomeAssistant-integration-for-Ambientika&category=integration)

### Manual Installation

1. Copy the `custom_components/ambientika` directory to your Home Assistant `config/custom_components/` folder
2. Restart Home Assistant
3. Add the "Ambientika for Home Assistant" integration via **Settings** > **Devices and Services** > **Integrations**

### HACS Installation

1. Add this repository to HACS custom repositories
2. Install the Ambientika integration
3. Restart Home Assistant
4. Configure the integration

## Configuration

Configuration is done through the Home Assistant UI:

### Initial Setup

1. **Credentials**: Enter your Ambientika account credentials
2. **Zone Sync**: Configure synchronization preferences
   - **Sync Zones to Floors**: Enable to create floors for zones (recommended for multi-zone setups)
   - **Sync Rooms to Areas**: Enable to create areas for rooms (recommended for organization)

### Management Controls

- **Zone Master Selection**: Change which device acts as master for each zone
- **Sync Controls**: Toggle switches for ongoing synchronization settings
- **Zone Status**: Monitor synchronization status and zone configuration

## Services

### Zone Synchronization Services

- `ambientika.sync_zones`: Manually trigger zone synchronization
- `ambientika.get_zone_status`: Get current zone synchronization status

### Service Parameters

```yaml
# Manual sync with options
service: ambientika.sync_zones
data:
  force_resync: true
  create_missing_floors: true
  create_missing_areas: true
```

## Advanced Features

### Zone Role Consistency

The integration implements zone role consistency to prevent API payload conflicts:

- Updates both `rooms` and `zones` arrays in house configuration
- Ensures device roles are synchronized across all API data structures
- Provides detailed debug logging for troubleshooting

### Enhanced Debugging

Comprehensive logging system with specific tags:

- `Zone role consistency`: Device role updates and validation
- `Zone:`: Zone initialization and master/slave assignments
- Device tracking with serial numbers and role changes

### Error Handling

- Graceful degradation when API endpoints are unavailable
- Fallback methods for device role updates
- Automatic retry logic with exponential backoff
- Comprehensive error reporting and recovery

## Troubleshooting

### Common Issues

1. **Zone Master Changes Not Working**: Check logs for "Zone role consistency" messages
2. **Devices Not Syncing**: Verify zone synchronization settings and run manual sync
3. **Missing Areas/Floors**: Enable sync options and trigger manual synchronization

### Debug Information

Enable debug logging by adding to `configuration.yaml`:

```yaml
logger:
  logs:
    custom_components.ambientika: debug
```

Look for these debug message patterns:

- `Zone role consistency:` - Device role update processes
- `Zone:` - Zone initialization and device assignments
- `Zone sync:` - Area/floor synchronization activities

## Contributing

Contributions are welcome! Please read the [Contribution Guidelines](CONTRIBUTING.md) for details on our code of conduct and the process for submitting pull requests.

### Development Setup

#### Prerequisites

1. Clone the repository
2. Set up a development environment with Home Assistant
3. Install dependencies: `pip install -r requirements.txt`

#### Test the Integration with Docker

Use a local Home Assistant container with the repository `config/` directory.

1. Prepare the custom component in the test config:

   ```bash
   mkdir -p config/custom_components
   rsync -a --delete custom_components/ambientika/ config/custom_components/ambientika/
   ```

2. Start Home Assistant in Docker:

   ```bash
   docker run --name ambientika-ha-test --rm -it \
     -p 8123:8123 \
     -v "$(pwd)/config:/config" \
     ghcr.io/home-assistant/home-assistant:stable
   ```

3. Open `http://localhost:8123` and complete the onboarding flow if needed.
4. Go to **Settings → Devices & Services → Add Integration** and add **Ambientika for Home Assistant**.
5. Enter your Ambientika credentials and verify entities are created (sensors/selects/buttons).
6. Validate behavior:
   - Change a select value (fan/mode/humidity/light sensor) and verify device state updates.
   - Trigger `ambientika.refresh_devices` from **Developer Tools → Services**.
   - Check logs for `custom_components.ambientika` warnings/errors.

When you change code, sync files again and restart the container.

```bash
rsync -a --delete custom_components/ambientika/ config/custom_components/ambientika/
docker restart ambientika-ha-test
```

#### Setting Up Debug Credentials

For development and testing, you'll need to configure API credentials. The repository includes a secure credential management system:

1. **Copy the credentials template**:

   ```bash
   cp debug/credentials.py.template debug/credentials.py
   ```

2. **Update with your credentials**:
   Edit `debug/credentials.py` and replace the placeholder values:

   ```python
   # Ambientika API Credentials
   AMBIENTIKA_USERNAME = "your_username@example.com"
   AMBIENTIKA_PASSWORD = "your_actual_password"
   ```

3. **Alternative: Environment Variables**:
   You can also set credentials via environment variables:
   ```bash
   export AMBIENTIKA_USERNAME="your_username@example.com"
   export AMBIENTIKA_PASSWORD="your_actual_password"
   ```

#### Credential Loading Priority

The debug scripts use the following priority order for credentials:

1. Local `debug/credentials.py` file (if exists)
2. Environment variables `AMBIENTIKA_USERNAME` and `AMBIENTIKA_PASSWORD`
3. Default test values (will show warning)

#### Security Notes

- `debug/credentials.py` is **automatically ignored by git** - your credentials will never be committed
- The template file `debug/credentials.py.template` shows the expected format
- Never commit actual credentials to the repository
- All debug scripts automatically use the secure credential helper

#### Running Debug Scripts

Once credentials are configured, you can run debug scripts:

```bash
# Test API structure and responses
python debug/test_api_structure.py

# Test device wrapper functionality
python debug/test_device_wrapper.py

# Other debug utilities
python debug/fetch_device_status.py
```

#### Development Guidelines

1. Follow the testing guidelines in CONTRIBUTING.md
2. Use the credential helper in any new debug scripts
3. Ensure credentials are never hardcoded in committed files
4. Test with actual API credentials during development

### API Documentation

The project maintains comprehensive API documentation based on the official Ambientika Swagger specification:

#### Available Files

- **`swagger.json`** - Complete OpenAPI 3.0.1 specification (minified)
- **`swagger_formatted.json`** - Human-readable formatted version
- **`swagger_summary.json`** - Generated summary with key metrics
- **`docs/API_REFERENCE.md`** - Comprehensive integration-focused documentation

#### Updating API Documentation

To fetch the latest API specification:

```bash
# Update Swagger documentation from live API
./scripts/update_swagger.sh
```

The update script will:

- Download the latest Swagger specification
- Generate formatted and summary versions
- Check for enum changes that might affect the integration
- Provide guidance on required code updates

#### Key API Information

- **Base URL**: `https://app.ambientika.eu:4521`
- **Authentication**: JWT token-based
- **Endpoints**: 42 available endpoints
- **Data Models**: 39 schemas including device, house, and zone models
- **Key Enums**: OperatingMode, FanSpeed, HumidityLevel, AirQuality

For detailed endpoint documentation and usage examples, see `docs/API_REFERENCE.md`.

## Version History

### v1.2.1 (Current)

- **Runtime Stabilization**: UTC-aware datetime handling in periodic sync and token expiry
- **Entity Registration Cleanup**: Removed duplicate diagnostic sensor creation path from management platform
- **Null-Safe Zone Parsing**: Tolerates missing zones/rooms/devices in API payloads with structured warnings
- **API Client Fix**: Resolved `houses()` method shadowing by cache attributes
- **Lint Cleanup**: Fixed pre-existing F821/F841 issues
- **Regression Tests**: Added focused tests for all blocker fixes

### v1.2.0

- **Zone-Aware Master Data Consumption**: Complete implementation
- **Zone Role Consistency**: API payload consistency fixes
- **Enhanced Zone Management**: Comprehensive zone master selection
- **Area/Floor Synchronization**: Bi-directional sync with Home Assistant
- **Management Platform**: Diagnostic and control entities
- **Enhanced Debugging**: Detailed logging and troubleshooting

### v1.1.0

- Basic zone support and device management
- Core sensor and select entities

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For issues and feature requests, please use the [GitHub Issues](https://github.com/ambientika/HomeAssistant-integration-for-Ambientika/issues) page.
