import asyncio
from onvif import ONVIFCamera

# --- Configuration ---
# BEST PRACTICE: Do not hardcode credentials in production code.
# Use environment variables, a secrets manager, or a config file.
CAMERA_IP = "192.168.68.125"  # Replace with your camera's IP address
ONVIF_PORT = 8000  # Default ONVIF port is often 80, check your camera's docs
CAMERA_USER = "admin"  # Replace with your camera's username
CAMERA_PASS = "password"  # Replace with your camera's password


async def get_rtsp_stream_uri():
    """
    Connects to an ONVIF camera and retrieves the RTSP stream URI.

    This function demonstrates the best practice of using the ONVIF media
    service to dynamically discover the stream URI, rather than hardcoding it.
    """
    print(f"--- Connecting to camera: {CAMERA_IP} ---")

    # Define the camera's WSDL directory. This is where the ONVIF protocol
    # definitions are stored. The library will use these to communicate.
    # This should be adapted to the location of your `wsdl` folder from the library.
    # Often, you can omit this if the library can find it automatically.
    # For this example, we assume it's in a standard location.

    mycam = ONVIFCamera(CAMERA_IP, ONVIF_PORT, CAMERA_USER, CAMERA_PASS)

    try:
        # The 'await' keyword is used for asynchronous operations.
        # This connects to the camera and retrieves its capabilities.
        mycam.update_xaddrs()
        print("Successfully connected to camera and retrieved services.")

        # Create a media service object
        media_service = mycam.create_media_service()
        print("Media service created.")

        # Get the list of available media profiles
        profiles = media_service.GetProfiles()
        print(f"Found {len(profiles)} media profiles.")

        if not profiles:
            print("Error: No media profiles found on the camera.")
            return None

        # --- Profile Selection ---
        # For this example, we'll select the first profile.
        # In a real application, you might inspect profiles to find one
        # that matches your desired resolution, encoding (H.264/H.265), etc.
        # For example:
        # for p in profiles:
        #     if p.VideoEncoderConfiguration.Encoding == 'H264':
        #         token = p.token
        #         break
        token = profiles[0].token
        print(f"Selected profile token: {token}")

        # Create a stream setup object
        stream_setup = {"Stream": "RTP-Unicast", "Transport": {"Protocol": "RTSP"}}

        # Request the stream URI for the selected profile
        print("Requesting stream URI...")
        uri_response = media_service.GetStreamUri(
            {"StreamSetup": stream_setup, "ProfileToken": token}
        )

        if uri_response and uri_response.Uri:
            rtsp_uri = uri_response.Uri
            print(f"\n✅ --- RTSP URI Found --- ✅")
            print(f"URL: {rtsp_uri}")

            # ONVIF often returns a URI with '127.0.0.1' or a placeholder.
            # We need to replace it with the actual camera IP.
            # This is a common and critical step.
            from urllib.parse import urlparse, urlunparse

            parsed_uri = urlparse(rtsp_uri)
            if parsed_uri.hostname in ["127.0.0.1", "localhost"]:
                print(
                    f"Warning: URI contains placeholder hostname '{parsed_uri.hostname}'. Replacing with camera IP."
                )
                rtsp_uri = urlunparse(
                    parsed_uri._replace(netloc=f"{CAMERA_IP}:{parsed_uri.port or 554}")
                )
                print(f"Corrected URL: {rtsp_uri}")

            return rtsp_uri
        else:
            print("Error: Failed to retrieve stream URI.")
            return None

    except Exception as e:
        print(f"An error occurred: {e}")
        return None


if __name__ == "__main__":
    # In Python 3.7+, you can use asyncio.run()
    rtsp_url = asyncio.run(get_rtsp_stream_uri())

    if rtsp_url:
        print("\n--- How to use this URL ---")
        print(f"VLC: Open Network Stream -> {rtsp_url}")
        print(f'FFmpeg: ffmpeg -i "{rtsp_url}" -c copy output.mp4')
        print(f'OpenCV (Python): cap = cv2.VideoCapture("{rtsp_url}")')
