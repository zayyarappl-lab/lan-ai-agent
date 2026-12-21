# Printer playbook

Symptoms: cannot print, jobs stuck, printer offline.

Checks:

1. Find printers in inventory
2. Ping printer IP
3. Check TCP 9100 and 631
4. Check this Mac print queue with `lpstat -t`
5. Show the real queue or reachability error

Safe fix after Yes:

- clear this Mac print queue
- recheck queue and printer ports

Do not factory-reset the printer unless the user confirms a later, explicit action.
