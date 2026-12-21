# NVR / CCTV playbook

Symptoms: camera offline, no recording, NVR unreachable.

Checks:

1. Find NVR and camera devices in inventory
2. Ping NVR
3. Check HTTP/HTTPS, RTSP 554, and vendor ports
4. Ping cameras if known

Do not reboot the NVR unless the user confirms.
