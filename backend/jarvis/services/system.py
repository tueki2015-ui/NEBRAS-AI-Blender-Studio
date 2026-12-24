from __future__ import annotations
import platform
import shutil
import time
from typing import Any
import psutil

_BOOT_TIME = psutil.boot_time()


def get_vitals() -> dict[str, Any]:
    vm = psutil.virtual_memory()
    try:
        battery = psutil.sensors_battery()
    except (OSError, RuntimeError):
        battery = None
    disk = shutil.disk_usage("/")
    net = psutil.net_if_stats()
    return {
        "cpu_percent": psutil.cpu_percent(interval=None),
        "ram_percent": vm.percent,
        "ram_used_gb": round(vm.used / (1024 ** 3), 1),
        "ram_total_gb": round(vm.total / (1024 ** 3), 1),
        "battery_percent": round(battery.percent) if battery else None,
        "battery_plugged": battery.power_plugged if battery else None,
        "disk_percent": round((disk.used / disk.total) * 100, 1) if disk.total else 0,
        "uptime_seconds": max(0, int(time.time() - _BOOT_TIME)),
        "platform": platform.platform(),
        "network_connected": any(item.isup for item in net.values()),
    }
