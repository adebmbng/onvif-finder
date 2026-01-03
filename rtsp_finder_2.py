import asyncio
import json
import requests
from requests.auth import HTTPDigestAuth
from onvif import ONVIFCamera
from urllib.parse import urlparse, urlunparse

# --- Configuration ---
# BEST PRACTICE: Use environment variables or a config file in production.
CAMERA_IP = "192.168.68.125"  # Replace with your camera's IP
ONVIF_PORT = 8000  # Replace with your camera's ONVIF port
CAMERA_USER = ""  # Replace with your camera's username
CAMERA_PASS = "password"  # Replace with your camera's password


class OnvifController:
    """A controller to manage ONVIF camera operations."""

    def __init__(self, ip, port, user, password):
        self.ip = ip
        self.port = port
        self.user = user
        self.password = password
        self.cam = None
        self.media_service = None
        self.imaging_service = None

    async def connect(self):
        """Connect to the camera and initialize services."""
        print(f"--- Connecting to camera: {self.ip} ---")
        self.cam = ONVIFCamera(self.ip, self.port, self.user, self.password)
        self.cam.update_xaddrs()

        self.media_service = self.cam.create_media_service()
        self.imaging_service = self.cam.create_imaging_service()
        print("Successfully connected and services initialized.")

    def _correct_uri(self, uri: str) -> str:
        """Corrects the URI returned by the camera if it uses a placeholder IP."""
        parsed_uri = urlparse(uri)
        if parsed_uri.hostname in ["127.0.0.1", "localhost", "0.0.0.0"]:
            print(
                f"Warning: URI contains placeholder hostname '{parsed_uri.hostname}'. Replacing with camera IP."
            )
            # Use the camera's IP and the original port (or 554 as a fallback for RTSP)
            port = parsed_uri.port or 554
            corrected_netloc = f"{self.ip}:{port}"
            uri = urlunparse(parsed_uri._replace(netloc=corrected_netloc))
            print(f"Corrected URI: {uri}")
        return uri

    async def get_stream_uri(self, stream_type="main"):
        """
        Gets the RTSP URI for the main or sub stream.

        Args:
            stream_type (str): 'main' for the highest resolution profile,
                               'sub' for the lowest resolution profile.
        """
        if not self.media_service:
            raise ConnectionError("Not connected to camera. Call connect() first.")

        profiles = self.media_service.GetProfiles()

        if not profiles:
            print("Error: No media profiles found.")
            return None

        # --- Profile Selection Logic ---
        target_profile = None
        if stream_type == "main":
            # Select the profile with the highest resolution
            target_profile = max(
                profiles,
                key=lambda p: p.VideoEncoderConfiguration.Resolution.Width
                * p.VideoEncoderConfiguration.Resolution.Height,
            )
            print(
                f"Selected Main Stream Profile: {target_profile.Name} ({target_profile.VideoEncoderConfiguration.Resolution.Width}x{target_profile.VideoEncoderConfiguration.Resolution.Height})"
            )
        elif stream_type == "sub":
            # Select the profile with the lowest resolution
            target_profile = min(
                profiles,
                key=lambda p: p.VideoEncoderConfiguration.Resolution.Width
                * p.VideoEncoderConfiguration.Resolution.Height,
            )
            print(
                f"Selected Sub Stream Profile: {target_profile.Name} ({target_profile.VideoEncoderConfiguration.Resolution.Width}x{target_profile.VideoEncoderConfiguration.Resolution.Height})"
            )
        else:
            raise ValueError("Invalid stream_type. Use 'main' or 'sub'.")

        # Request the stream URI
        req = self.media_service.create_type("GetStreamUri")
        req.StreamSetup = {"Stream": "RTP-Unicast", "Transport": {"Protocol": "RTSP"}}
        req.ProfileToken = target_profile.token

        response = await self.media_service.GetStreamUri(req)

        if response and response.Uri:
            return self._correct_uri(response.Uri)
        return None

    async def get_snapshot(self, filename="snapshot.jpg"):
        """
        Gets a still image snapshot and saves it to a file.

        Args:
            filename (str): The path to save the snapshot image.
        """
        if not self.media_service or not self.imaging_service:
            raise ConnectionError("Not connected to camera. Call connect() first.")

        # Get the highest resolution profile for the best quality snapshot
        profiles = await self.media_service.GetProfiles()
        if not profiles:
            print("Error: No media profiles found.")
            return False

        target_profile = max(
            profiles,
            key=lambda p: p.VideoEncoderConfiguration.Resolution.Width
            * p.VideoEncoderConfiguration.Resolution.Height,
        )
        print(f"Requesting snapshot from profile: {target_profile.Name}")

        req = self.imaging_service.create_type("GetSnapshotUri")
        req.ProfileToken = target_profile.token

        response = await self.imaging_service.GetSnapshotUri(req)

        if not response or not response.Uri:
            print("Error: Failed to get snapshot URI.")
            return False

        snapshot_uri = self._correct_uri(response.Uri)
        print(f"Snapshot URI found: {snapshot_uri}")

        # --- Download the image ---
        # BEST PRACTICE: Snapshot URLs often require authentication.
        # HTTP Digest Auth is common for cameras.
        print("Downloading snapshot...")
        try:
            auth = HTTPDigestAuth(self.user, self.password)
            response = requests.get(snapshot_uri, auth=auth, timeout=10)
            response.raise_for_status()  # Raises an HTTPError for bad responses (4xx or 5xx)

            with open(filename, "wb") as f:
                f.write(response.content)
            print(f"✅ Snapshot saved successfully to '{filename}'")
            return True
        except requests.exceptions.HTTPError as err:
            print(f"HTTP Error downloading snapshot: {err}")
            # Fallback to Basic Auth if Digest fails (less common but possible)
            try:
                print("Trying HTTP Basic Auth as a fallback...")
                auth = requests.auth.HTTPBasicAuth(self.user, self.password)
                response = requests.get(snapshot_uri, auth=auth, timeout=10)
                response.raise_for_status()
                with open(filename, "wb") as f:
                    f.write(response.content)
                print(
                    f"✅ Snapshot saved successfully to '{filename}' with Basic Auth."
                )
                return True
            except Exception as basic_err:
                print(f"Failed with both Digest and Basic auth: {basic_err}")
                return False
        except Exception as e:
            print(f"An error occurred while downloading the snapshot: {e}")
            return False


async def main():
    """Main function to demonstrate the OnvifController."""
    controller = OnvifController(CAMERA_IP, ONVIF_PORT, CAMERA_USER, CAMERA_PASS)

    try:
        await controller.connect()

        # --- Get Main Stream ---
        print("\n--- 1. GETTING MAIN STREAM ---")
        main_stream_uri = controller.get_stream_uri(stream_type="main")
        if main_stream_uri:
            print(f"✅ Main Stream RTSP URI: {dict(main_stream_uri)}")

        # --- Get Sub Stream ---
        print("\n--- 2. GETTING SUB STREAM ---")
        sub_stream_uri = controller.get_stream_uri(stream_type="sub")
        if sub_stream_uri:
            print(f"✅ Sub Stream RTSP URI: {sub_stream_uri.Uri}")

        # --- Get Snapshot ---
        print("\n--- 3. GETTING SNAPSHOT ---")
        snapshot = controller.get_snapshot("snapshot_from_camera.jpg")
        if snapshot:
            print(f"✅ Snapshot saved successfully.")
            print(f"{snapshot.Uri}")

    except Exception as e:
        print(f"\nAn error occurred in the main execution: {e}")


if __name__ == "__main__":
    asyncio.run(main())
