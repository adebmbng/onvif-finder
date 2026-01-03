# ONVIF Camera Stream Finder

A collection of Python scripts for discovering and accessing RTSP streams and snapshot URIs from ONVIF-compliant IP cameras. These tools help you automatically discover camera capabilities, retrieve stream URLs, and test various authentication methods.

## Features

- 🎥 **Automatic RTSP Stream Discovery** - Find main and sub-stream URLs from ONVIF cameras
- 📸 **Snapshot URI Discovery** - Retrieve HTTP snapshot endpoints with authentication support
- 🔐 **Multiple Authentication Methods** - Support for Basic and Digest HTTP authentication
- 🔍 **Debug Mode** - Test multiple endpoints and authentication methods
- 📊 **Profile Analysis** - Discover all camera profiles with resolution, encoding, and bitrate info
- ✅ **URI Correction** - Automatically fix localhost/127.0.0.1 placeholders with actual camera IPs

## Scripts

### 1. `onvif_complete_finder.py`

The most comprehensive script that discovers all available streams and snapshots from an ONVIF camera.

**Features:**

- Discovers all media profiles and their configurations
- Retrieves RTSP URIs for all profiles (main and sub-streams)
- Gets snapshot URIs for all profiles
- Tests snapshot download with multiple authentication methods (Basic and Digest)
- Tries alternative snapshot endpoint paths
- Provides detailed usage examples for VLC, FFmpeg, and OpenCV

### 2. `rtps_finder.py`

A simple, straightforward script to retrieve the primary RTSP stream URI.

**Features:**

- Quick connection to ONVIF camera
- Retrieves the first available RTSP stream
- Automatically corrects placeholder hostnames
- Minimal dependencies

### 3. `rtsp_finder_2.py`

An object-oriented approach with a reusable controller class.

**Features:**

- `OnvifController` class for managing camera operations
- Select main or sub-stream by resolution
- Snapshot download with Digest and Basic auth fallback
- Clean, modular code structure

## Installation

### Prerequisites

- Python 3.7 or higher
- ONVIF-compliant IP camera

### Install Dependencies

```bash
pip install -r requirements.txt
```

## Configuration

Before running any script, update the camera credentials in the configuration section:

```python
CAMERA_IP = "192.168.1.100"      # Your camera's IP address
ONVIF_PORT = 80                  # ONVIF port (typically 80, 8000, or 8080)
CAMERA_USER = "admin"            # Camera username
CAMERA_PASS = "your_password"    # Camera password
```

**⚠️ Security Note:** For production use, store credentials in environment variables or a secure configuration file instead of hardcoding them.

## Usage

### Quick Start - Find RTSP Stream

```bash
python rtps_finder.py
```

### Complete Discovery - All Streams and Snapshots

```bash
python onvif_complete_finder.py
```

This will:

1. Connect to the camera
2. Discover all media profiles
3. Retrieve RTSP URIs for all streams
4. Get snapshot URIs
5. Test snapshot downloads with various authentication methods
6. Print a comprehensive summary with usage examples

### Using the Controller Class

```python
from rtsp_finder_2 import OnvifController
import asyncio

async def main():
    controller = OnvifController("192.168.1.100", 8000, "admin", "password")
    await controller.connect()
    
    # Get main stream
    main_uri = await controller.get_stream_uri(stream_type="main")
    print(f"Main stream: {main_uri}")
    
    # Get sub stream
    sub_uri = await controller.get_stream_uri(stream_type="sub")
    print(f"Sub stream: {sub_uri}")
    
    # Download snapshot
    await controller.get_snapshot("snapshot.jpg")

asyncio.run(main())
```

## Output Examples

### Stream Discovery Output

```
📺 MAIN STREAM:
   Resolution: 1920x1080
   Encoding: H264
   RTSP URL: rtsp://192.168.1.100:554/stream1

📱 SUB STREAMS (1 found):
   Sub Stream 1:
     Resolution: 640x480
     Encoding: H264
     RTSP URL: rtsp://192.168.1.100:554/stream2

📸 SNAPSHOTS (2 found):
   Snapshot 1 (1920x1080):
     HTTP URL: http://192.168.1.100:80/onvif-http/snapshot?Profile_1
```

### Usage with Common Tools

**VLC Media Player:**

```bash
# Open Network Stream
rtsp://admin:password@192.168.1.100:554/stream1
```

**FFmpeg:**

```bash
# Record 30 seconds of video
ffmpeg -i "rtsp://admin:password@192.168.1.100:554/stream1" -t 30 -c copy output.mp4
```

**OpenCV (Python):**

```python
import cv2
cap = cv2.VideoCapture("rtsp://admin:password@192.168.1.100:554/stream1")
ret, frame = cap.read()
```

**cURL (Snapshot):**

```bash
curl -u admin:password "http://192.168.1.100:80/onvif-http/snapshot?Profile_1" -o snapshot.jpg
```

## Troubleshooting

### Common Issues

1. **Connection Timeout**
   - Verify camera IP and port are correct
   - Ensure camera is on the same network
   - Check firewall settings

2. **Authentication Failure**
   - Verify username and password
   - Some cameras require enabling ONVIF in settings
   - Try different ONVIF ports (80, 8000, 8080)

3. **Localhost/127.0.0.1 in URLs**
   - Scripts automatically fix this by replacing with actual camera IP
   - If issues persist, check camera's network configuration

4. **Snapshot Download Fails**
   - The script tests both Basic and Digest authentication
   - Try the alternative paths tested in debug mode
   - Some cameras use non-standard snapshot endpoints

5. **No Media Profiles Found**
   - Ensure ONVIF is enabled on the camera
   - Verify the ONVIF port is correct
   - Check camera documentation for ONVIF support

## Security Best Practices

1. **Never commit credentials** to version control
2. **Use environment variables** for sensitive data:

   ```python
   import os
   CAMERA_USER = os.getenv('CAMERA_USER', 'admin')
   CAMERA_PASS = os.getenv('CAMERA_PASS')
   ```

3. **Use HTTPS/TLS** when available
4. **Restrict network access** to camera management interfaces
5. **Change default passwords** on all cameras

## Dependencies

- `onvif-zeep` - ONVIF protocol implementation
- `aiohttp` - Async HTTP client for snapshot downloads
- `requests` - HTTP library for synchronous operations
- `opencv-python` (optional) - For RTSP frame capture

## Compatibility

Tested with:

- Python 3.7+
- Various ONVIF Profile S and Profile T cameras
- Common camera brands (Hikvision, Dahua, Axis, Amcrest, etc.)

## Contributing

Contributions are welcome! Please feel free to submit issues or pull requests.

## License

MIT License - Feel free to use and modify as needed.

## Acknowledgments

- Built with [onvif-zeep](https://github.com/FalkTannhaeuser/python-onvif-zeep)
- ONVIF protocol specification: [onvif.org](https://www.onvif.org/)

## Resources

- [ONVIF Official Website](https://www.onvif.org/)
- [ONVIF Application Programmer's Guide](https://www.onvif.org/specs/DocMap-2.4.2.html)
- [Python ONVIF Zeep Documentation](https://github.com/FalkTannhaeuser/python-onvif-zeep)
