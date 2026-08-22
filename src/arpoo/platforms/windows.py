"""Windows-specific memory telemetry for ARPOO."""

from __future__ import annotations

import ctypes
import platform

from ..models import MemorySnapshot, utc_now


class MEMORYSTATUSEX(ctypes.Structure):
    """ctypes representation of the Windows MEMORYSTATUSEX structure."""

    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def collect_snapshot() -> MemorySnapshot:
    """Collect physical-memory and commit-limit telemetry through Kernel32."""

    if platform.system().lower() != "windows":
        raise RuntimeError("The Windows adapter can only run on Windows.")

    status = MEMORYSTATUSEX()
    status.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GlobalMemoryStatusEx.argtypes = [ctypes.POINTER(MEMORYSTATUSEX)]
    kernel32.GlobalMemoryStatusEx.restype = ctypes.c_bool
    if not kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise ctypes.WinError(ctypes.get_last_error())

    return MemorySnapshot(
        platform="windows",
        total_physical_bytes=int(status.ullTotalPhys),
        available_physical_bytes=int(status.ullAvailPhys),
        total_commit_bytes=int(status.ullTotalPageFile),
        available_commit_bytes=int(status.ullAvailPageFile),
        collected_at=utc_now(),
    )
