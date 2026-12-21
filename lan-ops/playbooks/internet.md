# Internet playbook

Symptoms: no internet, DNS fail, websites timeout.

Checks:

1. LAN gateway ping
2. Public IP ping `1.1.1.1`
3. DNS lookup
4. HTTPS fetch

If gateway fails, the fault is local LAN or router.
If gateway works and public ping fails, the fault is WAN.
If ping works and DNS fails, the fault is DNS.
