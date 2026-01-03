import asyncio
import json
from onvif import ONVIFCamera
import aiohttp
import hashlib
import os
import re
from urllib.parse import urlparse, urlunparse

# --- Configuration ---
# BEST PRACTICE: Do not hardcode credentials in production code.
# Use environment variables, a secrets manager, or a config file.
CAMERA_IP = "192.168.68.127"  # Replace with your camera's IP address
ONVIF_PORT = 80  # Default ONVIF port is often 80, check your camera's docs
CAMERA_USER = "admin"  # Replace with your camera's username
CAMERA_PASS = "password"  # Replace with your camera's password


def fix_uri_hostname(uri, camera_ip):
    """Fix ONVIF URI hostname if it contains localhost or 127.0.0.1"""
    parsed_uri = urlparse(uri)
    if parsed_uri.hostname in ["127.0.0.1", "localhost"]:
        print(
            f"Warning: URI contains placeholder hostname '{parsed_uri.hostname}'. Replacing with camera IP."
        )
        fixed_uri = urlunparse(
            parsed_uri._replace(netloc=f"{camera_ip}:{parsed_uri.port or 554}")
        )
        print(f"Corrected URL: {fixed_uri}")
        return fixed_uri
    return uri


def create_digest_response(
    username, password, method, uri, realm, nonce, qop=None, nc="00000001", cnonce=None
):
    """Create digest authentication response"""
    if cnonce is None:
        import secrets

        cnonce = secrets.token_hex(8)

    # HA1 = MD5(username:realm:password)
    ha1 = hashlib.md5(f"{username}:{realm}:{password}".encode()).hexdigest()

    # HA2 = MD5(method:uri)
    ha2 = hashlib.md5(f"{method}:{uri}".encode()).hexdigest()

    if qop:
        # response = MD5(HA1:nonce:nc:cnonce:qop:HA2)
        response = hashlib.md5(
            f"{ha1}:{nonce}:{nc}:{cnonce}:{qop}:{ha2}".encode()
        ).hexdigest()
        return f'Digest username="{username}", realm="{realm}", nonce="{nonce}", uri="{uri}", qop="{qop}", nc="{nc}", cnonce="{cnonce}", response="{response}"'
    else:
        # response = MD5(HA1:nonce:HA2)
        response = hashlib.md5(f"{ha1}:{nonce}:{ha2}".encode()).hexdigest()
        return f'Digest username="{username}", realm="{realm}", nonce="{nonce}", uri="{uri}", response="{response}"'


async def test_snapshot_with_digest(snapshot_uri, username, password):
    """Test downloading snapshot with digest authentication"""
    print(f"\n🔐 Testing Digest Authentication: {snapshot_uri}")

    try:
        async with aiohttp.ClientSession() as session:
            # First request to get authentication challenge
            async with session.get(
                snapshot_uri, timeout=aiohttp.ClientTimeout(total=5)
            ) as response:
                if response.status == 401:
                    auth_header = response.headers.get("WWW-Authenticate", "")
                    print(f"   Auth challenge: {auth_header}")

                    # Parse digest challenge
                    realm_match = re.search(r'realm="([^"]+)"', auth_header)
                    nonce_match = re.search(r'nonce="([^"]+)"', auth_header)
                    qop_match = re.search(r'qop="([^"]+)"', auth_header)

                    if realm_match and nonce_match:
                        realm = realm_match.group(1)
                        nonce = nonce_match.group(1)
                        qop = qop_match.group(1) if qop_match else None

                        # Create digest response
                        parsed_uri = urlparse(snapshot_uri)
                        uri_path = parsed_uri.path

                        auth_response = create_digest_response(
                            username, password, "GET", uri_path, realm, nonce, qop
                        )

                        print(f"   Sending digest auth...")

                        # Second request with digest authentication
                        headers = {"Authorization": auth_response}
                        async with session.get(
                            snapshot_uri,
                            headers=headers,
                            timeout=aiohttp.ClientTimeout(total=10),
                        ) as auth_resp:
                            print(f"   Digest auth status: {auth_resp.status}")
                            print(
                                f"   Content-Type: {auth_resp.headers.get('Content-Type', 'Unknown')}"
                            )

                            if auth_resp.status == 200:
                                content = await auth_resp.read()
                                print(f"   Content-Length: {len(content)} bytes")

                                if len(content) > 0:
                                    filename = f"digest_snapshot_{CAMERA_IP.replace('.', '_')}.jpg"
                                    with open(filename, "wb") as f:
                                        f.write(content)
                                    print(f"   ✅ Saved as: {filename}")
                                    return True
                                else:
                                    print(f"   ⚠️  Empty response body")
                            else:
                                error_body = await auth_resp.text()
                                print(f"   Error: {error_body[:200]}...")
                    else:
                        print(f"   ❌ Could not parse digest challenge")

                elif response.status == 200:
                    print(f"   ✅ No authentication required!")
                    content = await response.read()
                    print(f"   Content-Length: {len(content)} bytes")

                    if len(content) > 0:
                        filename = f"no_auth_snapshot_{CAMERA_IP.replace('.', '_')}.jpg"
                        with open(filename, "wb") as f:
                            f.write(content)
                        print(f"   ✅ Saved as: {filename}")
                        return True
                else:
                    print(f"   ⚠️  Unexpected status: {response.status}")

    except Exception as e:
        print(f"   ❌ Error: {e}")

    return False


async def get_all_stream_uris():
    """
    Connects to an ONVIF camera and retrieves all available RTSP stream URIs
    and snapshot URIs from all profiles.
    """
    print(f"--- Connecting to camera: {CAMERA_IP} ---")

    # Get the correct WSDL directory path
    import onvif

    wsdl_dir = os.path.join(os.path.dirname(onvif.__file__), "wsdl")
    print(f"Using WSDL directory: {wsdl_dir}")

    mycam = ONVIFCamera(
        CAMERA_IP, ONVIF_PORT, CAMERA_USER, CAMERA_PASS, wsdl_dir=wsdl_dir
    )

    try:
        # Connect to camera and retrieve services
        await mycam.update_xaddrs()
        print("Successfully connected to camera and retrieved services.")

        devicemgmt_service = await mycam.create_devicemgmt_service()
        capabilities = await devicemgmt_service.GetCapabilities({"Category": "All"})
        print("Camera services initialized.")

        dt = await devicemgmt_service.GetSystemDateAndTime()
        print(f"Camera time: {dt}")
        # Create media service object
        media_service = await mycam.create_media_service()
        print("Media service created.")

        media_functions = dir(media_service)
        print(f"Media service functions: {media_functions}")

        # Create imaging service object
        imaging_service = await mycam.create_imaging_service()
        print("Imaging service created.")

        # print all function in imaging_service
        imaging_functions = dir(imaging_service)
        print(f"Imaging service functions: {imaging_functions}")

        # ptz_service = await mycam.create_ptz_service()
        # print("PTZ service created.")

        # print(f"PTZ service functions: {dir(ptz_service)}")

        # Get all available media profiles
        profiles = await media_service.GetProfiles()
        print(f"Found {len(profiles)} media profiles.")

        if not profiles:
            print("Error: No media profiles found on the camera.")
            return None

        results = {"main_stream": None, "sub_streams": [], "snapshots": []}

        # Create stream setup object for RTSP
        stream_setup = {"Stream": "RTP-Unicast", "Transport": {"Protocol": "RTSP"}}

        print("\n=== Analyzing all profiles ===")

        for i, profile in enumerate(profiles):
            # print(
            #     f"PTZ service capabilities: {await ptz_service.GetCapabilities(profile.token)}"
            # )
            print(f"\n--- Profile {i + 1}: {profile.token} ---")
            print({json.dumps(profile, default=str, indent=4)})

            # Get profile details
            if (
                hasattr(profile, "VideoEncoderConfiguration")
                and profile.VideoEncoderConfiguration
            ):
                video_config = profile.VideoEncoderConfiguration
                resolution = (
                    f"{video_config.Resolution.Width}x{video_config.Resolution.Height}"
                )
                encoding = video_config.Encoding
                framerate = (
                    video_config.RateControl.FrameRateLimit
                    if hasattr(video_config.RateControl, "FrameRateLimit")
                    else "N/A"
                )
                bitrate = (
                    video_config.RateControl.BitrateLimit
                    if hasattr(video_config.RateControl, "BitrateLimit")
                    else "N/A"
                )

                print(f"  Resolution: {resolution}")
                print(f"  Encoding: {encoding}")
                print(f"  Frame Rate: {framerate}")
                print(f"  Bitrate: {bitrate}")

            # Get RTSP stream URI for this profile
            try:
                uri_response = await media_service.GetStreamUri(
                    {"StreamSetup": stream_setup, "ProfileToken": profile.token}
                )

                if uri_response and uri_response.Uri:
                    rtsp_uri = fix_uri_hostname(uri_response.Uri, CAMERA_IP)

                    stream_info = {
                        "profile_token": profile.token,
                        "profile_index": i,
                        "rtsp_uri": rtsp_uri,
                        "resolution": (
                            resolution if "resolution" in locals() else "Unknown"
                        ),
                        "encoding": encoding if "encoding" in locals() else "Unknown",
                    }

                    # Classify as main stream or sub stream
                    # Typically, first profile or highest resolution is main stream
                    if i == 0:
                        results["main_stream"] = stream_info
                        print(f"  RTSP URI (MAIN): {rtsp_uri}")
                    else:
                        results["sub_streams"].append(stream_info)
                        print(f"  RTSP URI (SUB): {rtsp_uri}")
                else:
                    print(f"  Failed to get RTSP URI for profile {profile.token}")

            except Exception as e:
                print(f"  Error getting RTSP URI for profile {profile.token}: {e}")

            # Get snapshot URI for this profile
            try:

                snapshot_response = await media_service.GetSnapshotUri(
                    {"ProfileToken": profile.token}
                )
                print(f"Snapshot response: {snapshot_response}")

                if snapshot_response and snapshot_response.Uri:
                    snapshot_uri = fix_uri_hostname(snapshot_response.Uri, CAMERA_IP)

                    snapshot_info = {
                        "profile_token": profile.token,
                        "profile_index": i,
                        "snapshot_uri": snapshot_uri,
                        "resolution": (
                            resolution if "resolution" in locals() else "Unknown"
                        ),
                    }

                    results["snapshots"].append(snapshot_info)
                    print(f"  Snapshot URI: {snapshot_uri}")
                else:
                    print(f"  Failed to get snapshot URI for profile {profile.token}")

            except Exception as e:
                print(f"  Error getting snapshot URI for profile {profile.token}: {e}")

        return results

    except Exception as e:
        print(f"An error occurred: {e}")
        return None
    finally:
        # Close the ONVIF camera connection
        if hasattr(mycam, "close") and callable(getattr(mycam, "close")):
            await mycam.close()


async def try_rtsp_snapshot(rtsp_uri):
    """Try to capture a snapshot from RTSP stream as alternative to HTTP snapshot"""
    print(f"\n📹 Trying RTSP snapshot from: {rtsp_uri}")

    try:
        import cv2

        # Open RTSP stream
        cap = cv2.VideoCapture(rtsp_uri)

        if not cap.isOpened():
            print(f"   ❌ Could not open RTSP stream")
            return False

        # Try to read a frame
        ret, frame = cap.read()

        if ret and frame is not None:
            filename = f"rtsp_snapshot_{CAMERA_IP.replace('.', '_')}.jpg"
            success = cv2.imwrite(filename, frame)

            if success:
                print(f"   ✅ RTSP snapshot saved as: {filename}")
                cap.release()
                return True
            else:
                print(f"   ❌ Failed to save RTSP snapshot")
        else:
            print(f"   ❌ Could not read frame from RTSP stream")

        cap.release()

    except ImportError:
        print(f"   ⚠️  OpenCV not available for RTSP snapshot")
    except Exception as e:
        print(f"   ❌ RTSP snapshot error: {e}")

    return False


async def debug_snapshot_endpoints(results):
    """Debug different snapshot endpoints and authentication methods"""
    print(f"\n--- Debugging Snapshot Endpoints ---")

    if not results["snapshots"]:
        print("No snapshot URIs found")
        return

    for i, snapshot_info in enumerate(results["snapshots"]):
        snapshot_uri = snapshot_info["snapshot_uri"]
        print(f"\n🔍 Testing Snapshot {i+1}: {snapshot_uri}")

        # Test 1: Basic auth with aiohttp
        await test_snapshot_download(snapshot_uri)

        # Test 2: Digest authentication
        await test_snapshot_with_digest(snapshot_uri, CAMERA_USER, CAMERA_PASS)

        # Test 3: Try alternative paths with digest auth
        base_url = f"http://{CAMERA_IP}:8000"
        test_paths = [
            "/tmpfs/auto.jpg",
            "/jpg/image.jpg",
            "/snapshot",
            "/cgi-bin/snapshot.cgi",
            "/axis-cgi/jpg/image.cgi",
            "/onvif-http/snapshot",
            f"/snapshot/{snapshot_info['profile_token']}",
        ]

        print(f"\n🔍 Testing alternative paths with digest auth...")

        for path in test_paths:
            test_url = base_url + path
            success = await test_snapshot_with_digest(
                test_url, CAMERA_USER, CAMERA_PASS
            )
            if success:
                print(f"   ✅ Working endpoint found: {test_url}")
                break


async def test_snapshot_download(snapshot_uri):
    """Test downloading a snapshot image"""
    print(f"\n--- Testing snapshot download ---")
    print(f"Snapshot URI: {snapshot_uri}")

    try:
        # Use basic auth for the HTTP request
        auth = aiohttp.BasicAuth(CAMERA_USER, CAMERA_PASS)

        async with aiohttp.ClientSession(auth=auth) as session:
            print(f"Making request with auth: {CAMERA_USER}:{'*' * len(CAMERA_PASS)}")
            async with session.get(
                snapshot_uri, timeout=aiohttp.ClientTimeout(total=10)
            ) as response:
                print(f"Response status: {response.status}")
                print(f"Response headers: {dict(response.headers)}")

                if response.status == 200:
                    print(f"✅ Snapshot downloaded successfully!")
                    print(
                        f"   Content-Type: {response.headers.get('Content-Type', 'Unknown')}"
                    )

                    content = await response.read()
                    print(f"   Content-Length: {len(content)} bytes")

                    # Save the image
                    filename = f"snapshot_{CAMERA_IP.replace('.', '_')}.jpg"
                    with open(filename, "wb") as f:
                        f.write(content)
                    print(f"   Saved as: {filename}")
                    return True
                else:
                    print(
                        f"❌ Failed to download snapshot. Status code: {response.status}"
                    )
                    # Read the error response body for more details
                    try:
                        error_body = await response.text()
                        print(f"   Error response body: {error_body}")
                    except:
                        print("   Could not read error response body")
                    return False

    except Exception as e:
        print(f"❌ Error downloading snapshot: {e}")
        return False


def print_summary(results):
    """Print a summary of all discovered streams and snapshots"""
    print("\n" + "=" * 60)
    print("🎥 ONVIF DISCOVERY SUMMARY")
    print("=" * 60)

    if results["main_stream"]:
        main = results["main_stream"]
        print(f"\n📺 MAIN STREAM:")
        print(f"   Resolution: {main['resolution']}")
        print(f"   Encoding: {main['encoding']}")
        print(f"   RTSP URL: {main['rtsp_uri']}")

    if results["sub_streams"]:
        print(f"\n📱 SUB STREAMS ({len(results['sub_streams'])} found):")
        for i, sub in enumerate(results["sub_streams"], 1):
            print(f"   Sub Stream {i}:")
            print(f"     Resolution: {sub['resolution']}")
            print(f"     Encoding: {sub['encoding']}")
            print(f"     RTSP URL: {sub['rtsp_uri']}")

    if results["snapshots"]:
        print(f"\n📸 SNAPSHOTS ({len(results['snapshots'])} found):")
        for i, snap in enumerate(results["snapshots"], 1):
            print(f"   Snapshot {i} ({snap['resolution']}):")
            print(f"     HTTP URL: {snap['snapshot_uri']}")

    print("\n" + "=" * 60)
    print("💡 USAGE EXAMPLES:")
    print("=" * 60)

    if results["main_stream"]:
        main_url = results["main_stream"]["rtsp_uri"]
        print(f"\n🎬 Main Stream:")
        print(f"   VLC: Open Network Stream -> {main_url}")
        print(f'   FFmpeg: ffmpeg -i "{main_url}" -c copy main_output.mp4')
        print(f'   OpenCV: cap = cv2.VideoCapture("{main_url}")')

    if results["sub_streams"]:
        sub_url = results["sub_streams"][0]["rtsp_uri"]
        print(f"\n📱 Sub Stream:")
        print(f"   VLC: Open Network Stream -> {sub_url}")
        print(f'   FFmpeg: ffmpeg -i "{sub_url}" -c copy sub_output.mp4')
        print(f'   OpenCV: cap = cv2.VideoCapture("{sub_url}")')

    if results["snapshots"]:
        snap_url = results["snapshots"][0]["snapshot_uri"]
        print(f"\n📸 Snapshot:")
        print(f"   Browser: {snap_url}")
        print(
            f'   Curl: curl -u {CAMERA_USER}:{CAMERA_PASS} "{snap_url}" -o snapshot.jpg'
        )
        print(
            f'   Python aiohttp: async with aiohttp.ClientSession(auth=aiohttp.BasicAuth("{CAMERA_USER}", "{CAMERA_PASS}")) as session:'
        )
        print(f'                       async with session.get("{snap_url}") as resp:')


if __name__ == "__main__":
    # Get all stream and snapshot URIs
    results = asyncio.run(get_all_stream_uris())

    if results:
        print_summary(results)

        # Debug snapshot endpoints if available
        if results["snapshots"]:
            asyncio.run(debug_snapshot_endpoints(results))
    else:
        print("❌ Failed to retrieve camera information.")
