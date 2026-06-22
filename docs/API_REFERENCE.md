# Ambientika API Reference

This document provides a comprehensive overview of the Ambientika API based on the Swagger specification persisted in this project.

## API Information

- **Title**: O.Erre Web Service
- **Version**: v1
- **OpenAPI**: 3.0.1
- **Base URL**: https://app.ambientika.eu:4521

## Swagger Documentation

The complete OpenAPI specification is available in the project:

- `swagger.json` - Original minified version
- `swagger_formatted.json` - Formatted for readability

## Key Endpoints

### Device Operations

#### POST /Device/change-mode

**Purpose**: Send change working mode command of device. Can also change Fan speed and Humidity level.

**Request Body**: `ChangeModeRequest`

```json
{
  "deviceSerialNumber": "string",
  "operatingMode": "Smart|Auto|ManualHeatRecovery|Night|AwayHome|Surveillance|TimedExpulsion|Expulsion|Intake|MasterSlaveFlow|SlaveMasterFlow|Off",
  "fanSpeed": "Low|Medium|High",
  "humidityLevel": "Dry|Normal|Moist"
}
```

#### GET /Device/device-status

**Purpose**: Get the last device status packet of the provided device

**Parameters**:

- `deviceSerialNumber` (query parameter)

**Response**: `StatusPacket` containing device state information

#### GET /Device/house-devices-status

**Purpose**: Gets the house device status for all devices in a house

### House Management

#### GET /House/houses

**Purpose**: Gets the houses of the current user

**Response**: Array of `House` objects

#### GET /House/house-devices

**Purpose**: Get the house devices of the provided house id

**Parameters**:

- `houseId` (query parameter)

**Response**: Array of `Device` objects

#### GET /House/configured-houses

**Purpose**: Get configured houses (with at least one master device) of the current user

### Authentication

#### POST /Users/authenticate

**Purpose**: Authenticates the specified user

**Request Body**: `AuthenticateRequest`

```json
{
  "Username": "string",
  "Password": "string"
}
```

**Response**: `AuthenticateResponse`

```json
{
  "jwtToken": "string",
  "expiresAt": "2025-08-27T17:31:50.000Z",
  "completeName": "string"
}
```

## Key Data Models

### Device Enums

#### OperatingMode

```
Smart, Auto, ManualHeatRecovery, Night, AwayHome, Surveillance,
TimedExpulsion, Expulsion, Intake, MasterSlaveFlow, SlaveMasterFlow, Off
```

#### FanSpeed

```
Low, Medium, High
```

#### HumidityLevel

```
Dry, Normal, Moist
```

#### AirQuality

```
VeryGood, Good, Medium, Poor, Bad
```

#### DeviceRole

```
Master, Slave, Standalone
```

#### LightSensorLevelEnum

```
Off, Low, Medium, High
```

### StatusPacket Structure

The `StatusPacket` model contains the following key fields:

- `operatingMode`: Current operating mode
- `fanSpeed`: Current fan speed setting
- `humidityLevel`: Current humidity level setting
- `temperature`: Current temperature reading
- `humidity`: Current humidity percentage
- `airQuality`: Current air quality assessment
- `humidityAlarm`: Boolean alarm state
- `filtersStatus`: Filter condition status
- `nightAlarm`: Night mode alarm state
- `deviceRole`: Master/Slave/Standalone role
- `lastOperatingMode`: Previous operating mode
- `lightSensorLevel`: Light sensor sensitivity level
- `signalStrenght`: Signal strength indicator
- `packetType`: Type of status packet
- `deviceType`: Type of device (e.g., "Ghost")
- `deviceSerialNumber`: Unique device identifier

### Device Structure

The `Device` model contains:

- `id`: Device database ID
- `serialNumber`: Unique hardware identifier
- `name`: User-assigned device name
- `deviceType`: Hardware type classification
- `room`: Associated room information
- `house_id`: Parent house identifier (added by integration)
- `house_name`: Parent house name (added by integration)

### House Structure

The `House` model contains:

- `id`: House database ID
- `name`: User-assigned house name
- `rooms`: Array of room objects (can be null)
- `zones`: Zone configuration information

## Integration Usage

### Current Implementation Status

The Home Assistant integration currently uses these key endpoints:

1. **Authentication**: `POST /Users/authenticate`
2. **House Discovery**: `GET /House/houses`
3. **Device Discovery**: `GET /House/house-devices`
4. **Device Status**: `GET /Device/device-status`
5. **Device Control**: `POST /Device/change-mode`

### Missing Endpoints for Future Implementation

The following endpoints are available but not yet implemented in the integration:

1. **Zone Management**:

   - `GET /House/user-zones` - Get user zones
   - `POST /House/add-zone` - Create new zones
   - `GET /House/zone-devices` - Get devices in zone

2. **Advanced Device Operations**:

   - `GET /Device/reset-filter` - Reset filter status
   - `GET /Device/send-device-config` - Send device configuration

3. **House Configuration**:

   - `POST /Device/apply-config` - Apply device role configuration
   - `GET /House/house-config-auto` - Get automatic house configuration

4. **Room Management**:
   - `GET /House/user-rooms` - Get user rooms
   - `POST /House/add-device-room` - Add device to room

## Development Notes

### Rate Limiting

The integration implements rate limiting with:

- Update interval: 1 minute (configurable in hub)
- Minimum time between requests: 15 seconds
- Cache invalidation for immediate updates when needed

### Error Handling

The API returns standard HTTP status codes:

- `200`: Success
- `400`: Bad Request (validation errors)
- `401`: Unauthorized (authentication required)
- `406`: Not Acceptable

### Authentication

- JWT token-based authentication
- Tokens have expiration time (`expiresAt` field)
- Refresh tokens available via `GET /Users/refresh-token`

### Zone Configuration

The API supports multiple zones per house, which allows:

- Master/slave device relationships
- Synchronized operation across zones
- Advanced airflow management

## Integration Improvements

Based on the Swagger specification, the following improvements could be implemented:

1. **Enhanced Zone Management**: Implement zone discovery and management services
2. **Filter Management**: Add filter reset and status monitoring
3. **Room Assignment**: Implement room-based device organization
4. **Advanced Configuration**: Add automatic house configuration features
5. **Token Refresh**: Implement automatic token refresh for long-running sessions

## File References

- **Swagger Specification**: `swagger.json`, `swagger_formatted.json`
- **API Client**: `custom_components/ambientika/api.py`
- **Hub Implementation**: `custom_components/ambientika/hub.py`, `custom_components/ambientika/enhanced_hub.py`
- **Constants**: `custom_components/ambientika/const.py`
