#!/bin/bash

# Ambientika API Swagger Update Script
# This script downloads the latest Swagger specification from the Ambientika API

set -e

API_BASE_URL="https://app.ambientika.eu:4521"
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SWAGGER_URL="${API_BASE_URL}/swagger/v1/swagger.json"

echo "=== Ambientika API Swagger Update Script ==="
echo "Project Directory: ${PROJECT_DIR}"
echo "Swagger URL: ${SWAGGER_URL}"
echo

# Download the Swagger JSON
echo "Downloading Swagger specification..."
if curl -k -s "${SWAGGER_URL}" -o "${PROJECT_DIR}/swagger.json"; then
    echo "✅ Successfully downloaded swagger.json"
else
    echo "❌ Failed to download Swagger specification"
    exit 1
fi

# Verify the file is valid JSON
echo "Validating JSON format..."
if python3 -m json.tool "${PROJECT_DIR}/swagger.json" > "${PROJECT_DIR}/swagger_formatted.json"; then
    echo "✅ JSON is valid, formatted version created"
else
    echo "❌ Invalid JSON format"
    exit 1
fi

# Extract API summary
echo "Generating API summary..."
python3 -c "
import json
import sys
from datetime import datetime

with open('${PROJECT_DIR}/swagger.json', 'r') as f:
    swagger = json.load(f)

summary = {
    'updated': datetime.now().isoformat(),
    'title': swagger['info']['title'],
    'version': swagger['info']['version'],
    'openapi_version': swagger['openapi'],
    'endpoints_count': len(swagger['paths']),
    'schemas_count': len(swagger['components']['schemas']),
    'endpoints': list(swagger['paths'].keys()),
    'key_schemas': [
        'Device', 'House', 'StatusPacket', 'ChangeModeRequest',
        'OperatingMode', 'FanSpeed', 'HumidityLevel', 'AirQuality'
    ]
}

with open('${PROJECT_DIR}/swagger_summary.json', 'w') as f:
    json.dump(summary, f, indent=2)

print(f'API Summary:')
print(f'- Title: {summary[\"title\"]}')
print(f'- Version: {summary[\"version\"]}')
print(f'- Endpoints: {summary[\"endpoints_count\"]}')
print(f'- Schemas: {summary[\"schemas_count\"]}')
print(f'- Updated: {summary[\"updated\"]}')
"

echo "✅ API summary generated: swagger_summary.json"
echo

# Check for enum changes that might affect the integration
echo "Checking for enum changes..."
python3 -c "
import json

with open('${PROJECT_DIR}/swagger.json', 'r') as f:
    swagger = json.load(f)

key_enums = ['OperatingMode', 'FanSpeed', 'HumidityLevel', 'LightSensorLevelEnum', 'AirQuality']
changes_detected = False

for enum_name in key_enums:
    if enum_name in swagger['components']['schemas']:
        schema = swagger['components']['schemas'][enum_name]
        if 'enum' in schema:
            print(f'{enum_name}: {schema[\"enum\"]}')

print()
print('⚠️  Check if any enum values have changed in const.py')
print('⚠️  Update integration code if new enum values are available')
"

echo
echo "=== Update Complete ==="
echo "Files updated:"
echo "  - swagger.json (original)"
echo "  - swagger_formatted.json (formatted)"
echo "  - swagger_summary.json (summary)"
echo
echo "Next steps:"
echo "  1. Review docs/API_REFERENCE.md for any needed updates"
echo "  2. Check custom_components/ambientika/const.py for enum changes"
echo "  3. Test integration with any new API features"
