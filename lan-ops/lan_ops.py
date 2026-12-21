#!/usr/bin/env python3
"""LAN Ops: discover, learn, diagnose, and approval-gated fixes for a Mac LAN."""
from __future__ import print_function

import argparse
import concurrent.futures
import datetime
import ipaddress
import json
import os
import re
import socket
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import OrderedDict

HOME = os.path.expanduser(os.environ.get("LAN_OPS_HOME", "~/.lan-ops"))
APP_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(HOME, "config.json")
INVENTORY_PATH = os.path.join(HOME, "inventory.json")
INCIDENTS_PATH = os.path.join(HOME, "incidents.jsonl")
SNAPSHOT_DIR = os.path.join(HOME, "snapshots")
HISTORY_PATH = os.path.join(HOME, "learn-history.jsonl")

DEFAULT_CONFIG = {
    "snmp_community": "public",
    "snmp_enabled": True,
    "discover_interval_seconds": 1800,
    "inventory_stale_seconds": 1800,
    "ping_timeout_ms": 800,
    "port_timeout_seconds": 0.4,
    "max_workers": 64,
    "allow_nmap": True,
}

PROBE_PORTS = [
    22, 23, 53, 80, 81, 88, 139, 443, 445, 515, 548, 554, 631, 3389,
    5000, 5001, 8000, 8080, 8081, 8443, 8554, 8888, 9000, 9100, 37777, 34567,
]

OUI = {
    "00:00:0c": "Cisco",
    "00:1a:2b": "Cisco",
    "00:1b:54": "Cisco",
    "00:50:56": "VMware",
    "00:0c:29": "VMware",
    "00:1c:42": "Parallels",
    "00:03:93": "Apple",
    "00:1b:63": "Apple",
    "00:25:00": "Apple",
    "3c:07:54": "Apple",
    "a4:83:e7": "Apple",
    "f0:18:98": "Apple",
    "ac:de:48": "Apple",
    "28:cf:e9": "Apple",
    "f4:5c:89": "Apple",
    "00:1d:7e": "Cisco-Linksys",
    "00:18:0a": "Cisco Meraki",
    "00:18:e7": "Cameo / Hikvision",
    "44:19:b6": "Hikvision",
    "4c:bd:8f": "Hikvision",
    "bc:ad:28": "Hikvision",
    "c0:56:e3": "Hikvision",
    "54:c4:15": "Hikvision",
    "3c:ef:8c": "Dahua",
    "4c:11:bf": "Dahua",
    "90:02:a9": "Dahua",
    "e0:50:8b": "Dahua",
    "00:12:17": "Cisco-Linksys",
    "00:1e:58": "D-Link",
    "00:22:b0": "D-Link",
    "1c:7e:e5": "D-Link",
    "00:1d:0f": "TP-Link",
    "50:c7:bf": "TP-Link",
    "60:32:b1": "TP-Link",
    "98:da:c4": "TP-Link",
    "c0:06:c3": "TP-Link",
    "14:cc:20": "TP-Link",
    "b0:4e:26": "TP-Link",
    "00:27:22": "Ubiquiti",
    "04:18:d6": "Ubiquiti",
    "24:a4:3c": "Ubiquiti",
    "44:d9:e7": "Ubiquiti",
    "68:d7:9a": "Ubiquiti",
    "70:a7:41": "Ubiquiti",
    "74:83:c2": "Ubiquiti",
    "78:8a:20": "Ubiquiti",
    "80:2a:a8": "Ubiquiti",
    "b4:fb:e4": "Ubiquiti",
    "dc:9f:db": "Ubiquiti",
    "f0:9f:c2": "Ubiquiti",
    "18:e8:29": "Ubiquiti",
    "fc:ec:da": "Ubiquiti",
    "00:0c:42": "MikroTik",
    "4c:5e:0c": "MikroTik",
    "6c:3b:6b": "MikroTik",
    "d4:ca:6d": "MikroTik",
    "48:8f:5a": "MikroTik",
    "00:1f:33": "Netgear",
    "20:4e:7f": "Netgear",
    "a0:04:60": "Netgear",
    "00:11:32": "Synology",
    "00:1b:21": "Intel",
    "3c:97:0e": "Wistron / printer",
    "00:00:48": "Epson",
    "00:26:ab": "Epson",
    "a4:ee:57": "Epson",
    "00:1e:8f": "Canon",
    "00:00:85": "Canon",
    "2c:9e:fc": "Canon",
    "00:80:77": "Brother",
    "00:1b:a9": "Brother",
    "30:05:5c": "Brother",
    "00:00:aa": "Xerox",
    "00:00:74": "Ricoh",
    "00:26:73": "Ricoh",
    "00:17:c8": "Kyocera",
    "00:c0:ee": "Kyocera",
    "00:1e:c0": "HP",
    "00:21:5a": "HP",
    "00:25:b3": "HP",
    "3c:d9:2b": "HP",
    "9c:b6:54": "HP",
    "b4:b5:2f": "HP",
    "00:1a:4b": "HP",
    "00:15:99": "Samsung",
    "00:16:6c": "Samsung",
    "5c:0a:5b": "Samsung",
    "00:1e:8c": "ASUS",
    "04:d4:c4": "ASUS",
    "2c:56:dc": "ASUS",
    "00:1d:60": "ASUS",
    "00:e0:4c": "Realtek",
    "52:54:00": "QEMU",
    "b8:27:eb": "Raspberry Pi",
    "dc:a6:32": "Raspberry Pi",
    "e4:5f:01": "Raspberry Pi",
    "28:6c:07": "Xiaomi",
    "64:09:80": "Xiaomi",
    "00:9e:c8": "Xiaomi",
    "00:1a:11": "Google",
    "54:60:09": "Google",
    "f4:f5:d8": "Google",
    "00:17:88": "Philips Hue",
    "ec:b5:fa": "Philips Hue",
    "00:1d:c9": "GainSpan / IoT",
    "24:0a:c4": "Espressif",
    "24:6f:28": "Espressif",
    "30:ae:a4": "Espressif",
    "84:cc:a8": "Espressif",
    "a4:cf:12": "Espressif",
    "cc:50:e3": "Espressif",
    "3c:71:bf": "Espressif",
    "00:1e:06": "Wibrain / NVR",
    "00:12:12": "Plus Corp / projector",
    "00:40:8c": "Axis",
    "ac:cc:8e": "Axis",
    "b8:a4:4f": "Axis",
    "00:0f:7c": "ACTi",
    "00:02:d1": "Vivotek",
    "00:0f:3d": "D-Link",
    "c8:3a:35": "Tenda",
    "50:2b:73": "Tenda",
    "d8:32:14": "Tenda",
    "00:e0:fc": "Huawei",
    "00:18:82": "Huawei",
    "48:46:fb": "Huawei",
    "70:8a:09": "Huawei",
    "c8:d1:5e": "Huawei",
    "00:1e:10": "Huawei",
    "00:25:9e": "Huawei",
    "20:f1:7c": "Huawei",
    "00:1f:c6": "ASUS",
    "00:0e:8f": "Sercomm / ISP router",
    "00:1f:90": "Actiontec",
    "00:26:5a": "D-Link",
    "14:d6:4d": "D-Link",
    "00:24:01": "D-Link",
    "00:50:7f": "DrayTek",
    "00:1d:aa": "DrayTek",
    "00:a0:c5": "Zyxel",
    "00:13:49": "Zyxel",
    "5c:e2:8c": "Zyxel",
    "00:0e:2e": "Edimax",
    "00:1f:1f": "Edimax",
    "00:90:a9": "Western Digital",
    "00:14:ee": "Western Digital",
    "00:00:c0": "Western Digital",
    "00:11:d8": "ASUS",
    "00:1f:c5": "Nintendo",
    "00:09:bf": "Nintendo",
    "00:17:ab": "Nintendo",
    "00:1a:e9": "Nintendo",
    "00:1b:ea": "Nintendo",
    "00:1c:be": "Nintendo",
    "00:1d:bc": "Nintendo",
    "00:1e:35": "Nintendo",
    "00:1f:32": "Nintendo",
    "00:21:47": "Nintendo",
    "00:22:aa": "Nintendo",
    "00:23:cc": "Nintendo",
    "00:24:f3": "Nintendo",
    "00:25:a0": "Nintendo",
    "00:26:59": "Nintendo",
    "8c:56:c5": "Nintendo",
    "98:b6:e9": "Nintendo",
    "00:1f:5b": "Apple",
    "00:1e:52": "Apple",
    "00:1d:4f": "Apple",
    "00:1c:b3": "Apple",
    "00:1b:63": "Apple",
    "00:16:cb": "Apple",
    "00:14:51": "Apple",
    "00:11:24": "Apple",
    "00:0d:93": "Apple",
    "00:0a:95": "Apple",
    "00:0a:27": "Apple",
    "00:05:02": "Apple",
    "00:03:93": "Apple",
    "00:30:65": "Apple",
    "00:0d:60": "IBM",
    "00:1a:64": "IBM",
    "00:14:5e": "IBM",
    "00:21:5e": "IBM",
    "00:0d:3a": "Microsoft",
    "00:12:5a": "Microsoft",
    "00:15:5d": "Microsoft",
    "00:17:fa": "Microsoft",
    "00:1d:d8": "Microsoft",
    "00:22:48": "Microsoft",
    "00:25:ae": "Microsoft",
    "00:50:f2": "Microsoft",
    "28:18:78": "Microsoft",
    "7c:1e:52": "Microsoft",
    "00:0c:6e": "ASUS",
    "00:11:2f": "ASUS",
    "00:13:d4": "ASUS",
    "00:15:f2": "ASUS",
    "00:17:31": "ASUS",
    "00:18:f3": "ASUS",
    "00:1a:92": "ASUS",
    "00:1b:fc": "ASUS",
    "00:1d:60": "ASUS",
    "00:1e:8c": "ASUS",
    "00:1f:c6": "ASUS",
    "00:22:15": "ASUS",
    "00:23:54": "ASUS",
    "00:24:8c": "ASUS",
    "00:26:18": "ASUS",
    "00:e0:18": "ASUS",
    "08:60:6e": "ASUS",
    "10:bf:48": "ASUS",
    "14:da:e9": "ASUS",
    "20:cf:30": "ASUS",
    "2c:4d:54": "ASUS",
    "30:5a:3a": "ASUS",
    "38:d5:47": "ASUS",
    "40:16:7e": "ASUS",
    "50:46:5d": "ASUS",
    "54:04:a6": "ASUS",
    "60:45:cb": "ASUS",
    "74:d0:2b": "ASUS",
    "88:d7:f6": "ASUS",
    "90:e6:ba": "ASUS",
    "ac:9e:17": "ASUS",
    "bc:ee:7b": "ASUS",
    "d8:50:e6": "ASUS",
    "e0:3f:49": "ASUS",
    "f4:6d:04": "ASUS",
    "00:1c:c0": "Intel",
    "00:1d:e0": "Intel",
    "00:1e:64": "Intel",
    "00:1f:3b": "Intel",
    "00:21:6a": "Intel",
    "00:22:fb": "Intel",
    "00:24:d7": "Intel",
    "00:26:c7": "Intel",
    "00:27:10": "Intel",
    "3c:a9:f4": "Intel",
    "68:05:ca": "Intel",
    "8c:70:5a": "Intel",
    "a4:4c:c8": "Intel",
    "00:1b:21": "Intel",
    "00:13:02": "Intel",
    "00:13:ce": "Intel",
    "00:15:00": "Intel",
    "00:16:6f": "Intel",
    "00:16:ea": "Intel",
    "00:18:de": "Intel",
    "00:19:d1": "Intel",
    "00:1b:77": "Intel",
    "00:1c:bf": "Intel",
    "00:02:b3": "Intel",
    "00:03:47": "Intel",
    "00:04:23": "Intel",
    "00:07:e9": "Intel",
    "00:0c:f1": "Intel",
    "00:0e:0c": "Intel",
    "00:0e:35": "Intel",
    "00:11:11": "Intel",
    "00:12:f0": "Intel",
    "00:13:e8": "Intel",
    "00:15:17": "Intel",
    "00:16:76": "Intel",
    "00:18:f8": "Dell",
    "00:19:b9": "Dell",
    "00:1a:a0": "Dell",
    "00:1c:23": "Dell",
    "00:1d:09": "Dell",
    "00:1e:4f": "Dell",
    "00:21:70": "Dell",
    "00:22:19": "Dell",
    "00:23:ae": "Dell",
    "00:24:e8": "Dell",
    "00:25:64": "Dell",
    "00:26:b9": "Dell",
    "14:18:77": "Dell",
    "18:03:73": "Dell",
    "18:a9:9b": "Dell",
    "18:fb:7b": "Dell",
    "24:b6:fd": "Dell",
    "34:17:eb": "Dell",
    "44:a8:42": "Dell",
    "5c:f9:dd": "Dell",
    "78:2b:cb": "Dell",
    "84:7b:eb": "Dell",
    "b8:2a:72": "Dell",
    "d4:be:d9": "Dell",
    "f8:bc:12": "Dell",
    "00:1a:6b": "Universal Global Scientific / printer",
    "00:00:aa": "Xerox",
    "00:00:f0": "Samsung",
    "00:12:fb": "Samsung",
    "00:13:77": "Samsung",
    "00:15:b9": "Samsung",
    "00:16:32": "Samsung",
    "00:17:c9": "Samsung",
    "00:18:af": "Samsung",
    "00:1a:8a": "Samsung",
    "00:1b:98": "Samsung",
    "00:1c:43": "Samsung",
    "00:1d:25": "Samsung",
    "00:1e:7d": "Samsung",
    "00:21:19": "Samsung",
    "00:23:39": "Samsung",
    "00:24:54": "Samsung",
    "00:26:37": "Samsung",
    "08:37:3d": "Samsung",
    "5c:0a:5b": "Samsung",
    "84:25:db": "Samsung",
    "00:80:92": "Silex / print server",
    "00:c0:02": "Sercomm",
    "00:0e:8f": "Sercomm",
    "00:90:a2": "CyberTAN / ISP",
    "00:1e:2a": "Netgear",
    "00:22:3f": "Netgear",
    "00:24:b2": "Netgear",
    "00:26:f2": "Netgear",
    "20:e5:2a": "Netgear",
    "28:c6:8e": "Netgear",
    "2c:b0:5d": "Netgear",
    "a0:21:b7": "Netgear",
    "c0:3f:0e": "Netgear",
    "e0:46:9a": "Netgear",
    "00:14:6c": "Netgear",
    "00:18:4d": "Netgear",
    "00:1b:2f": "Netgear",
    "00:1e:2a": "Netgear",
    "00:1f:33": "Netgear",
    "00:22:3f": "Netgear",
    "00:24:b2": "Netgear",
    "00:26:f2": "Netgear",
    "00:8e:f2": "Netgear",
    "00:0f:b5": "Netgear",
    "00:09:5b": "Netgear",
    "00:40:f4": "Cameo / router",
    "00:e0:4c": "Realtek",
    "00:1c:c4": "Hewlett Packard",
    "00:21:5a": "Hewlett Packard",
    "00:23:7d": "Hewlett Packard",
    "00:24:81": "Hewlett Packard",
    "00:25:b3": "Hewlett Packard",
    "00:26:55": "Hewlett Packard",
    "18:a9:05": "Hewlett Packard",
    "2c:27:d7": "Hewlett Packard",
    "2c:41:38": "Hewlett Packard",
    "2c:44:fd": "Hewlett Packard",
    "2c:59:e5": "Hewlett Packard",
    "2c:76:8a": "Hewlett Packard",
    "3c:4a:92": "Hewlett Packard",
    "3c:52:82": "Hewlett Packard",
    "3c:d9:2b": "Hewlett Packard",
    "40:a8:f0": "Hewlett Packard",
    "6c:3b:e5": "Hewlett Packard",
    "80:c1:6e": "Hewlett Packard",
    "9c:8e:99": "Hewlett Packard",
    "9c:b6:54": "Hewlett Packard",
    "a0:1d:48": "Hewlett Packard",
    "a0:2b:b8": "Hewlett Packard",
    "a0:48:1c": "Hewlett Packard",
    "a0:b3:cc": "Hewlett Packard",
    "a0:d3:c1": "Hewlett Packard",
    "b4:99:ba": "Hewlett Packard",
    "b4:b5:2f": "Hewlett Packard",
    "c8:cb:b8": "Hewlett Packard",
    "d8:9d:67": "Hewlett Packard",
    "d8:d3:85": "Hewlett Packard",
    "e8:39:35": "Hewlett Packard",
    "ec:8e:b5": "Hewlett Packard",
    "f4:ce:46": "Hewlett Packard",
    "fc:15:b4": "Hewlett Packard",
    "00:17:a4": "Hewlett Packard",
    "00:18:fe": "Hewlett Packard",
    "00:19:bb": "Hewlett Packard",
    "00:1a:4b": "Hewlett Packard",
    "00:1b:78": "Hewlett Packard",
    "00:1c:c4": "Hewlett Packard",
    "00:1e:0b": "Hewlett Packard",
    "00:1f:29": "Hewlett Packard",
    "00:21:5a": "Hewlett Packard",
    "00:22:64": "Hewlett Packard",
    "00:23:7d": "Hewlett Packard",
    "00:24:81": "Hewlett Packard",
    "00:25:b3": "Hewlett Packard",
    "00:26:55": "Hewlett Packard",
    "00:30:c1": "Hewlett Packard",
    "08:00:09": "Hewlett Packard",
    "00:08:02": "Hewlett Packard",
    "00:0b:cd": "Hewlett Packard",
    "00:0e:7f": "Hewlett Packard",
    "00:0f:20": "Hewlett Packard",
    "00:10:83": "Hewlett Packard",
    "00:11:0a": "Hewlett Packard",
    "00:12:79": "Hewlett Packard",
    "00:13:21": "Hewlett Packard",
    "00:14:38": "Hewlett Packard",
    "00:14:c2": "Hewlett Packard",
    "00:15:60": "Hewlett Packard",
    "00:16:35": "Hewlett Packard",
    "00:17:08": "Hewlett Packard",
    "00:18:71": "Hewlett Packard",
    "00:19:bb": "Hewlett Packard",
    "00:1a:4b": "Hewlett Packard",
    "00:1b:78": "Hewlett Packard",
    "00:1c:c4": "Hewlett Packard",
    "00:1d:b3": "Hewlett Packard",
    "00:1e:0b": "Hewlett Packard",
    "00:1f:29": "Hewlett Packard",
    "00:21:5a": "Hewlett Packard",
    "00:22:64": "Hewlett Packard",
    "00:23:7d": "Hewlett Packard",
    "00:24:81": "Hewlett Packard",
    "00:25:b3": "Hewlett Packard",
    "00:26:55": "Hewlett Packard",
    "00:30:6e": "Hewlett Packard",
    "00:30:c1": "Hewlett Packard",
    "08:00:09": "Hewlett Packard",
    "00:04:ea": "Hewlett Packard",
    "00:08:02": "Hewlett Packard",
    "00:0a:57": "Hewlett Packard",
    "00:0b:cd": "Hewlett Packard",
    "00:0d:9d": "Hewlett Packard",
    "00:0e:7f": "Hewlett Packard",
    "00:0f:20": "Hewlett Packard",
    "00:10:83": "Hewlett Packard",
    "00:11:0a": "Hewlett Packard",
    "00:12:79": "Hewlett Packard",
    "00:13:21": "Hewlett Packard",
    "00:14:38": "Hewlett Packard",
    "00:15:60": "Hewlett Packard",
    "00:16:35": "Hewlett Packard",
    "00:17:08": "Hewlett Packard",
    "00:18:fe": "Hewlett Packard",
    "00:1c:c4": "Hewlett Packard",
    "00:1d:b3": "Hewlett Packard",
    "00:1e:0b": "Hewlett Packard",
    "00:1f:29": "Hewlett Packard",
    "00:21:5a": "Hewlett Packard",
    "00:22:64": "Hewlett Packard",
    "00:23:7d": "Hewlett Packard",
    "00:24:81": "Hewlett Packard",
    "00:25:b3": "Hewlett Packard",
    "00:26:55": "Hewlett Packard",
    "00:30:6e": "Hewlett Packard",
    "00:30:c1": "Hewlett Packard",
    "08:00:09": "Hewlett Packard",
    "00:04:ea": "Hewlett Packard",
    "00:08:02": "Hewlett Packard",
    "00:0a:57": "Hewlett Packard",
    "00:0b:cd": "Hewlett Packard",
    "00:0d:9d": "Hewlett Packard",
    "00:0e:7f": "Hewlett Packard",
    "00:0f:20": "Hewlett Packard",
    "00:10:83": "Hewlett Packard",
    "00:11:0a": "Hewlett Packard",
    "00:12:79": "Hewlett Packard",
    "00:13:21": "Hewlett Packard",
    "00:14:38": "Hewlett Packard",
    "00:15:60": "Hewlett Packard",
    "00:16:35": "Hewlett Packard",
    "00:17:08": "Hewlett Packard",
    "00:18:fe": "Hewlett Packard",
    "00:1c:c4": "Hewlett Packard",
    "00:1d:b3": "Hewlett Packard",
    "00:1e:0b": "Hewlett Packard",
    "00:1f:29": "Hewlett Packard",
    "00:21:5a": "Hewlett Packard",
    "00:22:64": "Hewlett Packard",
    "00:23:7d": "Hewlett Packard",
    "00:24:81": "Hewlett Packard",
    "00:25:b3": "Hewlett Packard",
    "00:26:55": "Hewlett Packard",
    "00:30:6e": "Hewlett Packard",
    "00:30:c1": "Hewlett Packard",
    "08:00:09": "Hewlett Packard",
}

FIXES = OrderedDict([
    ("local-clear-print-queue", {
        "title": "Clear this Mac print queue",
        "risk": "low",
        "needs_yes": True,
    }),
    ("local-restart-cups", {
        "title": "Restart this Mac print service (CUPS)",
        "risk": "low",
        "needs_yes": True,
    }),
    ("local-flush-dns", {
        "title": "Flush this Mac DNS cache",
        "risk": "low",
        "needs_yes": True,
    }),
    ("recheck", {
        "title": "Recheck LAN status only",
        "risk": "none",
        "needs_yes": False,
    }),
])


def now_iso():
    return datetime.datetime.now().replace(microsecond=0).isoformat()


def ensure_home():
    for path in (HOME, SNAPSHOT_DIR):
        if not os.path.isdir(path):
            os.makedirs(path)


def load_json(path, default):
    if not os.path.isfile(path):
        return default
    try:
        with open(path, "r") as fh:
            return json.load(fh)
    except Exception:
        return default


def save_json(path, data):
    ensure_home()
    tmp = path + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(data, fh, indent=2, sort_keys=True)
        fh.write("\n")
    os.replace(tmp, path)


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    cfg.update(load_json(CONFIG_PATH, {}))
    return cfg


def run_cmd(args, timeout=15):
    try:
        proc = subprocess.Popen(
            args, stdout=subprocess.PIPE, stderr=subprocess.PIPE
        )
        out, err = proc.communicate(timeout=timeout)
        return proc.returncode, out.decode("utf-8", "replace"), err.decode("utf-8", "replace")
    except TypeError:
        # Python 3.9 communicate timeout exists; keep fallback anyway
        proc = subprocess.Popen(
            args, stdout=subprocess.PIPE, stderr=subprocess.PIPE
        )
        out, err = proc.communicate()
        return proc.returncode, out.decode("utf-8", "replace"), err.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        proc.kill()
        return 124, "", "timeout"
    except OSError as exc:
        return 127, "", str(exc)


def which(name):
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        candidate = os.path.join(folder, name)
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    extras = ["/usr/bin", "/usr/sbin", "/bin", "/sbin", "/opt/homebrew/bin", "/usr/local/bin"]
    for folder in extras:
        candidate = os.path.join(folder, name)
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def is_rfc1918(ip):
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return addr.is_private and not addr.is_loopback and not addr.is_link_local


def parse_ifconfig():
    code, out, _ = run_cmd(["ifconfig"], timeout=10)
    ifaces = []
    current = None
    for line in out.splitlines():
        if line and not line.startswith("\t") and not line.startswith(" "):
            name = line.split(":")[0]
            current = {"name": name, "ipv4": None, "netmask": None, "status": None, "mac": None}
            ifaces.append(current)
            continue
        if current is None:
            continue
        stripped = line.strip()
        if stripped.startswith("ether "):
            current["mac"] = stripped.split()[1].lower()
        elif stripped.startswith("inet "):
            parts = stripped.split()
            current["ipv4"] = parts[1]
            if "netmask" in parts:
                mask = parts[parts.index("netmask") + 1]
                if mask.startswith("0x"):
                    value = int(mask, 16)
                    current["netmask"] = ".".join(str((value >> shift) & 255) for shift in (24, 16, 8, 0))
                else:
                    current["netmask"] = mask
        elif stripped.startswith("status:"):
            current["status"] = stripped.split(":", 1)[1].strip()
    return ifaces


def lan_score(iface):
    name = iface["name"]
    ip = iface.get("ipv4")
    if not ip or not is_rfc1918(ip):
        return -1
    if name.startswith(("lo", "utun", "awdl", "llw", "bridge", "ap", "gif", "stf")):
        return -1
    score = 10
    if name == "en0":
        score += 50
    elif name.startswith("en"):
        score += 30
    if iface.get("status") == "active":
        score += 10
    return score


def default_gateway_for(iface_name):
    code, out, _ = run_cmd(["netstat", "-rn", "-f", "inet"], timeout=10)
    gateway = None
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 4 and parts[0] == "default" and parts[-1] == iface_name:
            if re.match(r"^\d+\.\d+\.\d+\.\d+$", parts[1]):
                gateway = parts[1]
    if gateway:
        return gateway
    code, out, _ = run_cmd(["route", "-n", "get", "default"], timeout=5)
    current_if = None
    current_gw = None
    for line in out.splitlines():
        if "interface:" in line:
            current_if = line.split(":", 1)[1].strip()
        if "gateway:" in line:
            current_gw = line.split(":", 1)[1].strip()
    if current_if == iface_name and current_gw and re.match(r"^\d+\.\d+\.\d+\.\d+$", current_gw):
        return current_gw
    return None


def detect_lan():
    ifaces = parse_ifconfig()
    ranked = sorted(ifaces, key=lan_score, reverse=True)
    chosen = None
    for iface in ranked:
        if lan_score(iface) >= 0:
            chosen = iface
            break
    if not chosen:
        return None
    ip = chosen["ipv4"]
    mask = chosen.get("netmask") or "255.255.255.0"
    network = ipaddress.IPv4Network("%s/%s" % (ip, mask), strict=False)
    gateway = default_gateway_for(chosen["name"])
    if not gateway:
        hosts = list(network.hosts())
        gateway = str(hosts[0]) if hosts else None
    hostname = socket.gethostname()
    return {
        "interface": chosen["name"],
        "ip": ip,
        "mac": chosen.get("mac"),
        "netmask": mask,
        "cidr": str(network),
        "gateway": gateway,
        "hostname": hostname,
        "detected_at": now_iso(),
    }


def ping_host(ip, timeout_ms):
    ping = which("ping") or "/sbin/ping"
    code, out, err = run_cmd([ping, "-c", "1", "-W", str(int(timeout_ms)), ip], timeout=max(2, int(timeout_ms / 1000.0) + 2))
    alive = code == 0
    rtt = None
    match = re.search(r"time[=<]([\d.]+)\s*ms", out)
    if match:
        rtt = float(match.group(1))
    return alive, rtt


def normalize_mac(mac):
    if not mac:
        return None
    parts = mac.lower().split(":")
    if len(parts) != 6:
        return mac.lower()
    return ":".join(p.zfill(2) for p in parts)


def arp_table():
    code, out, _ = run_cmd(["arp", "-a"], timeout=10)
    table = {}
    for line in out.splitlines():
        match = re.search(r"\((\d+\.\d+\.\d+\.\d+)\) at ([0-9a-f:]+)", line, re.I)
        if match:
            mac = normalize_mac(match.group(2))
            if mac and mac != "ff:ff:ff:ff:ff:ff" and "incomplete" not in line:
                table[match.group(1)] = mac
    return table


def arp_sweep(hosts, timeout_ms, workers):
    """Ping every address so the kernel fills ARP, even if ICMP replies are blocked."""
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(lambda ip: ping_host(ip, timeout_ms), hosts))
    return arp_table()


def reverse_name(ip):
    try:
        socket.setdefaulttimeout(0.6)
        name, _, _ = socket.gethostbyaddr(ip)
        return name
    except Exception:
        return None
    finally:
        socket.setdefaulttimeout(None)


def probe_port(ip, port, timeout):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        result = sock.connect_ex((ip, port))
        return result == 0
    except Exception:
        return False
    finally:
        sock.close()


def http_banner(ip, port, tls=False, timeout=1.2):
    scheme = "https" if tls else "http"
    url = "%s://%s:%s/" % (scheme, ip, port)
    ctx = None
    if tls:
        ctx = ssl._create_unverified_context()
    req = urllib.request.Request(url, headers={"User-Agent": "lan-ops/1.0"})
    try:
        resp = urllib.request.urlopen(req, timeout=timeout, context=ctx)
        body = resp.read(2048).decode("utf-8", "replace")
        server = resp.headers.get("Server")
        title = None
        match = re.search(r"<title[^>]*>(.*?)</title>", body, re.I | re.S)
        if match:
            title = re.sub(r"\s+", " ", match.group(1)).strip()
        return {"url": url, "status": getattr(resp, "status", None), "server": server, "title": title}
    except Exception:
        return None


def snmp_get(ip, oid, community, timeout=1):
    snmpget = which("snmpget")
    if not snmpget:
        return None
    code, out, err = run_cmd(
        [snmpget, "-v2c", "-c", community, "-t", str(timeout), "-r", "0", "-Oqv", ip, oid],
        timeout=timeout + 2,
    )
    if code != 0:
        return None
    value = out.strip().strip('"')
    return value or None


def vendor_from_mac(mac):
    if not mac:
        return None
    prefix = mac.lower()[0:8]
    return OUI.get(prefix)


def classify(device, lan):
    ports = set(device.get("open_ports") or [])
    title = " ".join(filter(None, [
        device.get("http_title") or "",
        device.get("https_title") or "",
        device.get("snmp_descr") or "",
        device.get("hostname") or "",
        device.get("vendor") or "",
    ])).lower()
    ip = device.get("ip")
    evidence = []
    role = "unknown"

    if ip == lan.get("gateway"):
        role = "router"
        evidence.append("default gateway")
    if ip == lan.get("ip"):
        role = "pc"
        evidence.append("this Mac")

    printer_hit = bool(ports.intersection({9100, 515, 631})) or any(
        word in title for word in ("printer", "laserjet", "officejet", "epson", "canon", "brother", "xerox", "ricoh", "kyocera")
    )
    nvr_hit = bool(ports.intersection({37777, 34567, 8000})) or any(
        word in title for word in ("nvr", "dvr", "hikvision", "dahua", "uniview", "recorder")
    )
    camera_hit = 554 in ports or any(word in title for word in ("camera", "ipc", "onvif", "rtsp"))
    ap_hit = any(word in title for word in ("access point", "unifi", "aruba", "wireless", "ssid", "wifi"))
    switch_hit = any(word in title for word in ("switch", "catalyst", "procurve", "arubaos-switch"))
    nas_hit = any(word in title for word in ("synology", "qnap", "nas")) or (5000 in ports or 5001 in ports)

    if printer_hit and role != "pc":
        role = "printer"
        evidence.append("print ports or printer banner")
    elif nvr_hit and role not in ("pc", "printer"):
        role = "nvr"
        evidence.append("NVR/DVR ports or banner")
    elif camera_hit and role not in ("pc", "printer", "nvr"):
        role = "camera"
        evidence.append("RTSP/camera banner")
    elif switch_hit and role not in ("pc",):
        role = "switch"
        evidence.append("switch banner")
    elif ap_hit and role not in ("pc", "router"):
        role = "ap"
        evidence.append("access point banner")
    elif nas_hit and role not in ("pc",):
        role = "nas"
        evidence.append("NAS ports or banner")
    elif role == "unknown":
        if ports.intersection({22, 445, 548, 3389, 139}):
            role = "pc"
            evidence.append("computer ports")
        elif 80 in ports or 443 in ports:
            role = "network-device"
            evidence.append("web management port")

    if device.get("vendor"):
        evidence.append("vendor " + device["vendor"])
    return role, evidence


def load_inventory():
    data = load_json(INVENTORY_PATH, None)
    if not data:
        return {"lan": None, "devices": [], "updated_at": None}
    return data


def inventory_age_seconds(inv):
    stamp = inv.get("updated_at")
    if not stamp:
        return None
    try:
        then = datetime.datetime.fromisoformat(stamp)
        return (datetime.datetime.now() - then).total_seconds()
    except Exception:
        return None


def merge_device(old, new):
    merged = dict(old or {})
    first_seen = merged.get("first_seen") or new.get("first_seen") or now_iso()
    merged.update(new)
    merged["first_seen"] = first_seen
    merged["last_seen"] = now_iso()
    return merged


def discover(quick=False):
    cfg = load_config()
    lan = detect_lan()
    if not lan:
        raise SystemExit("No private LAN IPv4 interface found. Connect this Mac to the LAN and retry.")

    network = ipaddress.IPv4Network(lan["cidr"], strict=False)
    hosts = [str(ip) for ip in network.hosts()]
    timeout_ms = int(cfg.get("ping_timeout_ms") or 800)
    workers = int(cfg.get("max_workers") or 64)

    alive = {}
    ping_ok = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        future_map = {pool.submit(ping_host, ip, timeout_ms): ip for ip in hosts}
        for fut in concurrent.futures.as_completed(future_map):
            ip = future_map[fut]
            try:
                ok, rtt = fut.result()
            except Exception:
                ok, rtt = False, None
            ping_ok[ip] = ok
            if ok:
                alive[ip] = rtt

    # Always include this Mac. Gateway and other hosts may block ICMP but still
    # appear in ARP after the sweep.
    alive.setdefault(lan["ip"], 0.0)
    ping_ok[lan["ip"]] = True

    arp = arp_table()
    network_ips = set(hosts)
    network_ips.add(str(network.network_address))
    for ip, mac in arp.items():
        if ip in network_ips or ipaddress.ip_address(ip) in network:
            alive.setdefault(ip, None)

    if lan.get("gateway"):
        alive.setdefault(lan["gateway"], None)

    if cfg.get("allow_nmap") and which("nmap") and not quick:
        code, out, err = run_cmd(
            ["nmap", "-sn", "-n", "-T4", "--max-retries", "1", "--host-timeout", "2s", lan["cidr"]],
            timeout=45,
        )
        for line in out.splitlines():
            match = re.search(r"Nmap scan report for (\d+\.\d+\.\d+\.\d+)", line)
            if match:
                alive.setdefault(match.group(1), None)
    old = load_inventory()
    old_by_ip = {d.get("ip"): d for d in old.get("devices") or []}
    devices = []
    port_timeout = float(cfg.get("port_timeout_seconds") or 0.4)
    community = cfg.get("snmp_community") or "public"
    snmp_on = bool(cfg.get("snmp_enabled"))

    def inspect(ip):
        mac = arp.get(ip)
        hostname = reverse_name(ip)
        open_ports = []
        if not quick:
            for port in PROBE_PORTS:
                if probe_port(ip, port, port_timeout):
                    open_ports.append(port)
        http = http_banner(ip, 80, False) if (not quick and 80 in open_ports) else None
        https = http_banner(ip, 443, True) if (not quick and 443 in open_ports) else None
        snmp_descr = snmp_name = snmp_loc = None
        if snmp_on and not quick:
            snmp_descr = snmp_get(ip, "1.3.6.1.2.1.1.1.0", community)
            snmp_name = snmp_get(ip, "1.3.6.1.2.1.1.5.0", community)
            snmp_loc = snmp_get(ip, "1.3.6.1.2.1.1.6.0", community)
        vendor = vendor_from_mac(mac)
        device = {
            "ip": ip,
            "mac": mac,
            "hostname": hostname or snmp_name,
            "vendor": vendor,
            "rtt_ms": alive.get(ip),
            "ping": bool(ping_ok.get(ip)),
            "arp": bool(mac),
            "open_ports": open_ports,
            "http_title": (http or {}).get("title"),
            "http_server": (http or {}).get("server"),
            "https_title": (https or {}).get("title"),
            "https_server": (https or {}).get("server"),
            "snmp_descr": snmp_descr,
            "snmp_name": snmp_name,
            "snmp_location": snmp_loc,
            "reachable": True,
            "first_seen": now_iso(),
        }
        role, evidence = classify(device, lan)
        device["role"] = role
        device["evidence"] = evidence
        return device

    inspect_ips = sorted(alive.keys(), key=lambda x: tuple(int(p) for p in x.split(".")))
    if quick:
        for ip in inspect_ips:
            mac = arp.get(ip)
            device = {
                "ip": ip,
                "mac": mac,
                "hostname": reverse_name(ip),
                "vendor": vendor_from_mac(mac),
                "rtt_ms": alive.get(ip),
                "ping": bool(ping_ok.get(ip)),
                "arp": bool(mac),
                "open_ports": (old_by_ip.get(ip) or {}).get("open_ports") or [],
                "http_title": (old_by_ip.get(ip) or {}).get("http_title"),
                "https_title": (old_by_ip.get(ip) or {}).get("https_title"),
                "snmp_descr": (old_by_ip.get(ip) or {}).get("snmp_descr"),
                "reachable": True,
                "first_seen": (old_by_ip.get(ip) or {}).get("first_seen") or now_iso(),
            }
            role, evidence = classify(device, lan)
            device["role"] = role
            device["evidence"] = evidence
            devices.append(merge_device(old_by_ip.get(ip), device))
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(32, workers)) as pool:
            futs = [pool.submit(inspect, ip) for ip in inspect_ips]
            for fut in concurrent.futures.as_completed(futs):
                device = fut.result()
                devices.append(merge_device(old_by_ip.get(device["ip"]), device))
        devices.sort(key=lambda d: tuple(int(p) for p in d["ip"].split(".")))

    # Keep previously seen devices as offline instead of deleting history.
    seen = {d["ip"] for d in devices}
    for old_dev in old.get("devices") or []:
        if old_dev.get("ip") not in seen:
            stale = dict(old_dev)
            stale["reachable"] = False
            stale["last_checked"] = now_iso()
            devices.append(stale)
    devices.sort(key=lambda d: tuple(int(p) for p in d["ip"].split(".")))

    inventory = {
        "lan": lan,
        "devices": devices,
        "updated_at": now_iso(),
        "mode": "quick" if quick else "full",
        "online_count": len([d for d in devices if d.get("reachable")]),
        "known_count": len(devices),
    }
    save_json(INVENTORY_PATH, inventory)
    snap = os.path.join(SNAPSHOT_DIR, datetime.datetime.now().strftime("%Y%m%d-%H%M%S") + ".json")
    save_json(snap, inventory)
    append_jsonl(HISTORY_PATH, {
        "at": now_iso(),
        "event": "discover",
        "mode": inventory["mode"],
        "online_count": inventory["online_count"],
        "known_count": inventory["known_count"],
        "cidr": lan["cidr"],
    })
    return inventory


def append_jsonl(path, row):
    ensure_home()
    with open(path, "a") as fh:
        fh.write(json.dumps(row, sort_keys=True) + "\n")


def ensure_inventory(force=False, quick=True):
    cfg = load_config()
    inv = load_inventory()
    age = inventory_age_seconds(inv)
    stale = age is None or age > float(cfg.get("inventory_stale_seconds") or 1800)
    if force or not inv.get("devices") or stale:
        return discover(quick=quick if inv.get("devices") else False)
    return inv


def format_device(dev):
    ports = ",".join(str(p) for p in (dev.get("open_ports") or [])) or "-"
    if not dev.get("reachable"):
        state = "down"
    elif dev.get("ping") is False:
        state = "arp"
    else:
        state = "up"
    name = dev.get("hostname") or dev.get("snmp_name") or "-"
    vendor = dev.get("vendor") or "-"
    return "%-15s  %-6s  %-14s  %-22s  %-16s  ports:%s" % (
        dev.get("ip"), state, dev.get("role") or "unknown", name[:22], vendor[:16], ports
    )


def print_inventory(inv, only_online=False):
    lan = inv.get("lan") or {}
    print("LAN: %s  iface=%s  this_mac=%s  gateway=%s" % (
        lan.get("cidr"), lan.get("interface"), lan.get("ip"), lan.get("gateway")
    ))
    print("Updated: %s  online=%s  known=%s" % (
        inv.get("updated_at"), inv.get("online_count"), inv.get("known_count")
    ))
    print("")
    for dev in inv.get("devices") or []:
        if only_online and not dev.get("reachable"):
            continue
        print(format_device(dev))
        extra = []
        if dev.get("http_title"):
            extra.append("http=" + dev["http_title"])
        if dev.get("https_title"):
            extra.append("https=" + dev["https_title"])
        if dev.get("snmp_descr"):
            extra.append("snmp=" + dev["snmp_descr"][:80])
        if extra:
            print("                 " + " | ".join(extra))


def lookup_devices(inv, query):
    q = (query or "").strip().lower()
    if not q:
        return inv.get("devices") or []
    hits = []
    for dev in inv.get("devices") or []:
        blob = " ".join([
            str(dev.get("ip") or ""),
            str(dev.get("mac") or ""),
            str(dev.get("hostname") or ""),
            str(dev.get("vendor") or ""),
            str(dev.get("role") or ""),
            str(dev.get("http_title") or ""),
            str(dev.get("https_title") or ""),
            str(dev.get("snmp_descr") or ""),
            str(dev.get("snmp_name") or ""),
        ]).lower()
        if q in blob:
            hits.append(dev)
    return hits


def dns_servers():
    code, out, _ = run_cmd(["scutil", "--dns"], timeout=8)
    servers = []
    for line in out.splitlines():
        match = re.search(r"nameserver\[\d+\]\s*:\s*(\S+)", line)
        if match and match.group(1) not in servers:
            servers.append(match.group(1))
    return servers


def wifi_info():
    info = {}
    code, out, _ = run_cmd(["networksetup", "-getairportnetwork", "en0"], timeout=8)
    info["airport"] = out.strip() or None
    code, out, _ = run_cmd(["ipconfig", "getsummary", "en0"], timeout=8)
    ssid = None
    for line in out.splitlines():
        if " SSID" in line or line.strip().startswith("SSID"):
            ssid = line.split(":", 1)[-1].strip()
    info["ssid"] = ssid
    info["summary"] = out.strip()[:500] if out else None
    return info


def local_print_status():
    code, out, err = run_cmd(["lpstat", "-t"], timeout=10)
    return (out or err or "").strip()


def check_host(ip, ports=None):
    cfg = load_config()
    alive, rtt = ping_host(ip, int(cfg.get("ping_timeout_ms") or 800))
    mac = arp_table().get(ip)
    result = {"ip": ip, "ping": alive, "rtt_ms": rtt, "arp": bool(mac), "mac": mac, "ports": {}}
    for port in ports or []:
        result["ports"][str(port)] = probe_port(ip, port, float(cfg.get("port_timeout_seconds") or 0.4))
    return result


def diagnose_internet(inv):
    lan = inv.get("lan") or detect_lan() or {}
    lines = ["PLAYBOOK: internet", "LAN gateway: %s" % lan.get("gateway")]
    gw_ok = False
    if lan.get("gateway"):
        gw = check_host(lan["gateway"], [53, 80, 443])
        gw_ok = gw["ping"]
        lines.append("Gateway ping: %s rtt=%s arp=%s mac=%s ports=%s" % (
            gw["ping"], gw["rtt_ms"], gw.get("arp"), gw.get("mac"), gw["ports"]
        ))
    pub = check_host("1.1.1.1")
    lines.append("Public ping 1.1.1.1: %s rtt=%s" % (pub["ping"], pub["rtt_ms"]))
    dns_ok = False
    try:
        socket.setdefaulttimeout(3)
        resolved = socket.getaddrinfo("example.com", 80)
        dns_ok = bool(resolved)
        lines.append("DNS example.com: OK %s" % resolved[0][4][0])
    except Exception as exc:
        lines.append("DNS example.com: FAIL %s" % exc)
    finally:
        socket.setdefaulttimeout(None)
    https_ok = False
    try:
        urllib.request.urlopen("https://example.com", timeout=5)
        https_ok = True
        lines.append("HTTPS example.com: OK")
    except Exception as exc:
        lines.append("HTTPS example.com: FAIL %s" % exc)
    lines.append("DNS servers: %s" % (", ".join(dns_servers()) or "none"))
    suggestion = "Internet path looks healthy."
    fix = None
    gw_arp = False
    if lan.get("gateway"):
        gw_arp = bool(arp_table().get(lan["gateway"]))
    gateway_present = gw_ok or gw_arp
    if not gateway_present:
        suggestion = "This Mac cannot reach the LAN gateway. Check Wi-Fi/cable, AP, switch, and router power."
    elif not dns_ok:
        suggestion = "Gateway is present, but DNS failed. Flush DNS or check router DNS."
        fix = "local-flush-dns"
    elif not https_ok:
        suggestion = "DNS works, but HTTPS failed. Check proxy, firewall, WAN, or captive portal."
    elif not pub["ping"]:
        suggestion = "DNS and HTTPS work. Public ping failed, likely ICMP filtering on WAN."
    elif not gw_ok and gw_arp:
        suggestion = "Internet works. Gateway is on the LAN by ARP but does not answer ping."
    lines.append("SUGGESTION: " + suggestion)
    if fix:
        lines.append("PROPOSED_FIX: lan-ops fix %s --yes" % fix)
        lines.append("ASK: Fix now? Yes / No")
    return "\n".join(lines), {"playbook": "internet", "suggestion": suggestion, "fix": fix}


def diagnose_printer(inv, query):
    lines = ["PLAYBOOK: printer"]
    printers = [d for d in inv.get("devices") or [] if d.get("role") == "printer"]
    named = lookup_devices(inv, query) if query else []
    named_printers = [d for d in named if d.get("role") == "printer" or "print" in query.lower()]
    targets = named_printers or printers
    queue = local_print_status()
    lines.append("This Mac print status:")
    lines.append(queue or "(no lpstat output)")
    if not targets:
        lines.append("No printer found in inventory. Run lan-ops discover, then check printer power and IP.")
        suggestion = "Discover the LAN and confirm the printer is online."
        lines.append("SUGGESTION: " + suggestion)
        return "\n".join(lines), {"playbook": "printer", "suggestion": suggestion, "fix": None}
    any_down = False
    for dev in targets:
        chk = check_host(dev["ip"], [9100, 631, 515, 80, 443])
        lines.append("Printer %s (%s) ping=%s ports=%s" % (
            dev["ip"], dev.get("hostname") or dev.get("http_title") or dev.get("vendor") or "printer",
            chk["ping"], chk["ports"]
        ))
        if not chk["ping"] or not any(chk["ports"].values()):
            any_down = True
    stuck = bool(re.search(r"\b\d+\b", queue)) and ("not ready" in queue.lower() or "offline" in queue.lower() or "unable" in queue.lower() or "stopped" in queue.lower())
    jobs = "no entries" not in queue.lower() and "printer" in queue.lower()
    suggestion = "Printer path looks reachable. If printing still fails, check paper, toner, and the selected printer on the PC."
    fix = None
    if any_down:
        suggestion = "A printer did not answer ping or print ports. Check printer power, cable/Wi-Fi, and IP."
    elif "offline" in queue.lower() or "unable" in queue.lower() or "stopped" in queue.lower() or stuck:
        suggestion = "The printer is reachable, but this Mac queue shows an error. Clear the local queue, then retry."
        fix = "local-clear-print-queue"
    elif jobs and ("+" in queue or "active" in queue.lower() or re.search(r"\w+-\d+", queue)):
        suggestion = "Jobs are sitting in this Mac queue. Clear the queue after confirming the printer is ready."
        fix = "local-clear-print-queue"
    lines.append("SUGGESTION: " + suggestion)
    if fix:
        lines.append("PROPOSED_FIX: lan-ops fix %s --yes" % fix)
        lines.append("ASK: Fix now? Yes / No")
    return "\n".join(lines), {"playbook": "printer", "suggestion": suggestion, "fix": fix}


def diagnose_wifi(inv):
    lines = ["PLAYBOOK: wifi"]
    lan = inv.get("lan") or {}
    wifi = wifi_info()
    lines.append("This Mac LAN IP: %s iface=%s" % (lan.get("ip"), lan.get("interface")))
    lines.append("Wi-Fi: %s" % (wifi.get("airport") or wifi.get("ssid") or "unknown"))
    if lan.get("gateway"):
        gw = check_host(lan["gateway"])
        lines.append("Gateway ping: %s rtt=%s arp=%s" % (gw["ping"], gw["rtt_ms"], gw.get("arp")))
    aps = [d for d in inv.get("devices") or [] if d.get("role") == "ap"]
    if not aps:
        lines.append("No device classified as AP yet. Inventory still lists other LAN devices.")
    for dev in aps:
        chk = check_host(dev["ip"], [80, 443])
        lines.append("AP %s ping=%s ports=%s" % (dev["ip"], chk["ping"], chk["ports"]))
    suggestion = "If this Mac has no LAN IP or cannot ping the gateway, reconnect Wi-Fi and check AP/router power."
    if lan.get("ip") and lan.get("gateway"):
        suggestion = "This Mac is on the LAN. If Wi-Fi is still bad, check AP reachability and signal, then gateway."
    lines.append("SUGGESTION: " + suggestion)
    return "\n".join(lines), {"playbook": "wifi", "suggestion": suggestion, "fix": None}


def diagnose_nvr(inv, query):
    lines = ["PLAYBOOK: nvr"]
    devices = [d for d in inv.get("devices") or [] if d.get("role") in ("nvr", "camera")]
    named = lookup_devices(inv, query)
    named = [d for d in named if d.get("role") in ("nvr", "camera") or True]
    # Prefer named hits that look like cameras/NVR, else all NVR/camera devices.
    named_cctv = [d for d in lookup_devices(inv, query) if d.get("role") in ("nvr", "camera")]
    targets = named_cctv or devices
    if not targets:
        lines.append("No NVR or camera classified yet.")
        # Still show devices with RTSP/vendor ports
        for dev in inv.get("devices") or []:
            ports = set(dev.get("open_ports") or [])
            if ports.intersection({554, 8000, 37777, 34567}):
                targets.append(dev)
    if not targets:
        lines.append("No camera/NVR ports found. Confirm the NVR IP and run lan-ops discover.")
        suggestion = "Discover the LAN and identify the NVR by IP or web title."
        lines.append("SUGGESTION: " + suggestion)
        return "\n".join(lines), {"playbook": "nvr", "suggestion": suggestion, "fix": None}
    down = []
    for dev in targets:
        chk = check_host(dev["ip"], [80, 443, 554, 8000, 37777, 34567])
        lines.append("%s %s ping=%s ports=%s title=%s" % (
            dev.get("role"), dev["ip"], chk["ping"], chk["ports"],
            dev.get("http_title") or dev.get("https_title") or "-"
        ))
        if not chk["ping"]:
            down.append(dev["ip"])
    suggestion = "NVR/camera path looks reachable from this Mac."
    if down:
        suggestion = "These CCTV devices did not answer ping: %s. Check PoE, switch port, camera power, and NVR network." % ", ".join(down)
    lines.append("SUGGESTION: " + suggestion)
    lines.append("NOTE: NVR reboot is not automatic. Confirm with the user before any recorder restart.")
    return "\n".join(lines), {"playbook": "nvr", "suggestion": suggestion, "fix": None}


def diagnose_network(inv, query):
    lines = ["PLAYBOOK: network"]
    lan = inv.get("lan") or {}
    lines.append("This Mac: %s  gateway: %s  cidr: %s" % (lan.get("ip"), lan.get("gateway"), lan.get("cidr")))
    if lan.get("gateway"):
        gw = check_host(lan["gateway"], [53, 80, 443])
        lines.append("Gateway ping: %s rtt=%s arp=%s ports=%s" % (gw["ping"], gw["rtt_ms"], gw.get("arp"), gw["ports"]))
    hits = lookup_devices(inv, query) if query else []
    if hits:
        for dev in hits[:12]:
            chk = check_host(dev["ip"], (dev.get("open_ports") or [])[:8])
            lines.append("Match %s role=%s ping=%s last_ports=%s" % (
                format_device(dev), dev.get("role"), chk["ping"], chk["ports"]
            ))
    else:
        lines.append("No inventory match for query. Current online devices:")
        for dev in inv.get("devices") or []:
            if dev.get("reachable"):
                lines.append("  " + format_device(dev))
    suggestion = "Use the ping and port results above as the real error. If one device is down and the gateway is up, the fault is that device, its cable/Wi-Fi, or its switch port."
    lines.append("SUGGESTION: " + suggestion)
    return "\n".join(lines), {"playbook": "network", "suggestion": suggestion, "fix": None}


def choose_playbook(question):
    q = (question or "").lower()
    if any(word in q for word in ("print", "printer", "spooler", "toner", "paper jam")):
        return "printer"
    if any(word in q for word in ("camera", "cctv", "nvr", "dvr", "recording")):
        return "nvr"
    if any(word in q for word in ("wifi", "wi-fi", "ssid", "wireless", "access point")):
        return "wifi"
    if any(word in q for word in ("internet", "wan", "dns", "website", "no internet")):
        return "internet"
    if any(word in q for word in ("inventory", "what is on", "list device", "scan", "discover", "who is on")):
        return "inventory"
    return "network"


def record_incident(question, report, meta):
    append_jsonl(INCIDENTS_PATH, {
        "at": now_iso(),
        "question": question,
        "playbook": (meta or {}).get("playbook"),
        "suggestion": (meta or {}).get("suggestion"),
        "fix": (meta or {}).get("fix"),
        "report": report,
    })


def cmd_doctor(_args):
    lan = detect_lan()
    print("lan-ops doctor")
    print("home: %s" % HOME)
    print("python: %s" % sys.version.split()[0])
    print("lan-ops: %s" % os.path.abspath(__file__))
    print("ping: %s" % (which("ping") or "missing"))
    print("snmpget: %s" % (which("snmpget") or "missing"))
    print("nmap: %s" % (which("nmap") or "missing (optional)"))
    print("lpstat: %s" % (which("lpstat") or "missing"))
    if not lan:
        print("LAN: NOT FOUND")
        return 1
    print("LAN: %s iface=%s ip=%s gateway=%s" % (lan["cidr"], lan["interface"], lan["ip"], lan["gateway"]))
    inv = load_inventory()
    print("inventory: %s devices, updated %s" % (len(inv.get("devices") or []), inv.get("updated_at")))
    return 0


def cmd_net(_args):
    lan = detect_lan()
    if not lan:
        print("No LAN found")
        return 1
    print(json.dumps(lan, indent=2))
    return 0


def cmd_discover(args):
    inv = discover(quick=args.quick)
    print_inventory(inv)
    return 0


def cmd_inventory(args):
    inv = ensure_inventory(force=False, quick=True)
    if args.json:
        print(json.dumps(inv, indent=2))
    else:
        print_inventory(inv)
    return 0


def cmd_status(args):
    inv = ensure_inventory(force=False, quick=True)
    query = " ".join(args.query) if args.query else ""
    devices = lookup_devices(inv, query) if query else (inv.get("devices") or [])
    print("STATUS %s" % now_iso())
    for dev in devices:
        ports = (dev.get("open_ports") or [80, 443])[:6]
        chk = check_host(dev["ip"], ports)
        print("%s ping=%s rtt=%s ports=%s" % (format_device(dev), chk["ping"], chk["rtt_ms"], chk["ports"]))
    return 0


def cmd_lookup(args):
    inv = ensure_inventory(force=False, quick=True)
    query = " ".join(args.query)
    hits = lookup_devices(inv, query)
    if not hits:
        print("No inventory match for: %s" % query)
        return 1
    for dev in hits:
        print(format_device(dev))
    return 0


def cmd_ask(args):
    question = " ".join(args.question).strip()
    if not question:
        print("Usage: lan-ops ask \"question\"")
        return 2
    inv = ensure_inventory(force=False, quick=True)
    playbook = choose_playbook(question)
    if playbook == "inventory":
        print("PLAYBOOK: inventory")
        print_inventory(inv)
        report = "inventory listed"
        meta = {"playbook": "inventory", "suggestion": "Inventory refreshed from LAN collectors.", "fix": None}
    elif playbook == "printer":
        report, meta = diagnose_printer(inv, question)
        print(report)
    elif playbook == "nvr":
        report, meta = diagnose_nvr(inv, question)
        print(report)
    elif playbook == "wifi":
        report, meta = diagnose_wifi(inv)
        print(report)
    elif playbook == "internet":
        report, meta = diagnose_internet(inv)
        print(report)
    else:
        report, meta = diagnose_network(inv, question)
        print(report)
    record_incident(question, report if playbook != "inventory" else "inventory listed", meta)
    return 0


def cmd_history(_args):
    if not os.path.isfile(INCIDENTS_PATH):
        print("No incidents recorded yet.")
        return 0
    with open(INCIDENTS_PATH, "r") as fh:
        rows = [json.loads(line) for line in fh if line.strip()]
    for row in rows[-20:]:
        print("%s  %s  %s" % (row.get("at"), row.get("playbook"), row.get("question")))
        if row.get("suggestion"):
            print("   %s" % row.get("suggestion"))
    return 0


def cmd_fix(args):
    action = args.action
    if action not in FIXES:
        print("Unknown fix. Available:")
        for name, meta in FIXES.items():
            print("  %s  %s" % (name, meta["title"]))
        return 2
    meta = FIXES[action]
    if meta["needs_yes"] and not args.yes:
        print("Refusing to run '%s' without --yes." % action)
        print("Ask the user first. After Yes, run: lan-ops fix %s --yes" % action)
        return 3
    print("FIX: %s" % meta["title"])
    if action == "recheck":
        inv = discover(quick=True)
        print_inventory(inv, only_online=True)
        return 0
    if action == "local-clear-print-queue":
        before = local_print_status()
        print("BEFORE:")
        print(before or "(empty)")
        code, out, err = run_cmd(["cancel", "-a"], timeout=15)
        print("cancel -a exit=%s %s %s" % (code, out.strip(), err.strip()))
        after = local_print_status()
        print("AFTER:")
        print(after or "(empty)")
        append_jsonl(INCIDENTS_PATH, {"at": now_iso(), "event": "fix", "action": action, "exit": code})
        return 0 if code == 0 else 1
    if action == "local-restart-cups":
        code, out, err = run_cmd(["launchctl", "kickstart", "-k", "system/org.cups.cupsd"], timeout=15)
        if code != 0:
            code2, out2, err2 = run_cmd(["sudo", "-n", "launchctl", "kickstart", "-k", "system/org.cups.cupsd"], timeout=15)
            print("CUPS restart exit=%s %s %s" % (code2, out2.strip(), err2.strip() or err.strip()))
            append_jsonl(INCIDENTS_PATH, {"at": now_iso(), "event": "fix", "action": action, "exit": code2})
            return 0 if code2 == 0 else 1
        print("CUPS restart exit=0")
        append_jsonl(INCIDENTS_PATH, {"at": now_iso(), "event": "fix", "action": action, "exit": 0})
        return 0
    if action == "local-flush-dns":
        code1, out1, err1 = run_cmd(["dscacheutil", "-flushcache"], timeout=10)
        code2, out2, err2 = run_cmd(["killall", "-HUP", "mDNSResponder"], timeout=10)
        print("dscacheutil exit=%s %s" % (code1, err1.strip()))
        print("mDNSResponder HUP exit=%s %s" % (code2, err2.strip()))
        ok = code1 == 0
        append_jsonl(INCIDENTS_PATH, {"at": now_iso(), "event": "fix", "action": action, "exit": 0 if ok else 1})
        return 0 if ok else 1
    return 2


def cmd_learn_cycle(_args):
    inv = discover(quick=True)
    print("learn-cycle updated %s online=%s known=%s" % (
        inv.get("updated_at"), inv.get("online_count"), inv.get("known_count")
    ))
    return 0


def build_parser():
    parser = argparse.ArgumentParser(prog="lan-ops", description="LAN discovery, diagnosis, and approval-gated fixes")
    sub = parser.add_subparsers(dest="cmd")

    sub.add_parser("doctor")
    sub.add_parser("net")
    p_disc = sub.add_parser("discover")
    p_disc.add_argument("--quick", action="store_true")
    p_inv = sub.add_parser("inventory")
    p_inv.add_argument("--json", action="store_true")
    p_status = sub.add_parser("status")
    p_status.add_argument("query", nargs="*")
    p_lookup = sub.add_parser("lookup")
    p_lookup.add_argument("query", nargs="+")
    p_ask = sub.add_parser("ask")
    p_ask.add_argument("question", nargs="+")
    p_diag = sub.add_parser("diagnose")
    p_diag.add_argument("question", nargs="+")
    sub.add_parser("history")
    p_fix = sub.add_parser("fix")
    p_fix.add_argument("action")
    p_fix.add_argument("--yes", action="store_true")
    sub.add_parser("learn-cycle")
    sub.add_parser("playbooks")
    return parser


def cmd_playbooks(_args):
    folder = os.path.join(APP_DIR, "playbooks")
    if not os.path.isdir(folder):
        print("No playbooks directory")
        return 1
    for name in sorted(os.listdir(folder)):
        if name.endswith(".md"):
            print(name)
    return 0


def main(argv=None):
    ensure_home()
    if not os.path.isfile(CONFIG_PATH):
        save_json(CONFIG_PATH, DEFAULT_CONFIG)
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.cmd:
        parser.print_help()
        return 2
    if args.cmd == "diagnose":
        args.question = args.question
        return cmd_ask(args)
    commands = {
        "doctor": cmd_doctor,
        "net": cmd_net,
        "discover": cmd_discover,
        "inventory": cmd_inventory,
        "status": cmd_status,
        "lookup": cmd_lookup,
        "ask": cmd_ask,
        "history": cmd_history,
        "fix": cmd_fix,
        "learn-cycle": cmd_learn_cycle,
        "playbooks": cmd_playbooks,
    }
    return commands[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main() or 0)
