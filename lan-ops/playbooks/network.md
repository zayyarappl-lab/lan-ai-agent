# Router / switch / PC playbook

Symptoms: one room offline, no IP, PC cannot reach printer or NVR.

Checks:

1. This Mac IP, gateway, DNS
2. Ping gateway
3. Ping the named device
4. Show switch/AP/router inventory status
5. For this Mac, show interface and route

A down gateway is a router/LAN fault.
A down single host with gateway up is a device, cable, Wi-Fi, or port fault.
