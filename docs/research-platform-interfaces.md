# ARPOO Platform Interface Notes

## Linux

The Linux kernel’s zram documentation describes zram as compressed RAM-based block devices exposed as `/dev/zram<id>`. It documents sysfs-based configuration, including selecting a compression algorithm before initialization, setting `disksize`, optionally setting a runtime-adjustable `mem_limit`, then creating and enabling swap with `mkswap` and `swapon`. It warns that callers must handle errors, and it documents reset/removal operations. ARPOO must treat every state-changing zram action as privileged and explicitly requested, never as a default side effect.

Sources:

- https://docs.kernel.org/admin-guide/blockdev/zram.html
- https://docs.kernel.org/admin-guide/sysctl/vm.html

## Windows

Microsoft documents `GlobalMemoryStatusEx` as the supported API that reports the current state of physical and virtual memory. ARPOO can use this API for native service telemetry. Microsoft documents `Win32_PageFileSetting` as the WMI class for page-file settings, which represents persistent settings rather than a replacement for the Windows memory manager. ARPOO must therefore default to monitoring and recommendations; any page-file configuration change must be explicit, administrative, recorded, and treated as a reboot-pending operation.

Sources:

- https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/nf-sysinfoapi-globalmemorystatusex
- https://learn.microsoft.com/en-us/windows/win32/cimwin32prov/win32-pagefilesetting

## Linux overcommit correction

`CommitLimit` and `Committed_AS` describe Linux overcommit accounting. The kernel documents three `vm.overcommit_memory` modes: heuristic mode (`0`, the default), always-overcommit mode (`1`), and strict non-overcommit mode (`2`). Consequently, ARPOO must treat commit headroom as a pressure signal on Linux only when strict overcommit mode (`2`) is active. In modes `0` and `1`, ARPOO still records the values but bases pressure classification on physical-memory availability instead of incorrectly treating virtual commitment as immediate memory pressure.

Source:

- https://www.kernel.org/doc/html/v5.7/vm/overcommit-accounting.html
