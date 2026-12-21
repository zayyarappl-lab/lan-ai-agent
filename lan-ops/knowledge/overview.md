# LAN knowledge

The agent learns this network from live collectors, not from guesses.

Device classes:

- router: default gateway, DHCP, DNS, WAN
- switch: ports, link, PoE, VLANs
- ap: Wi-Fi SSID, clients, uplink
- printer: queue, 9100/631, paper, toner
- nvr: recorder reachability, camera ports, disk
- camera: RTSP/ONVIF, ping, PoE path
- pc: this Mac and other clients

Safe learning:

- discover devices
- record first seen / last seen
- save incidents and results
- refresh status on a schedule

Unsafe without confirmation:

- reboot NVR
- change VLAN or firewall
- firmware update
- factory reset
