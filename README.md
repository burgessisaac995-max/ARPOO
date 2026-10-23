# ARPOO

**ARPOO** is a cross-platform **Augmented RAM Paging Orchestrator**. It monitors memory and virtual-memory pressure, classifies the current state, records an explainable decision, and can apply a narrowly scoped Linux tuning action only when an administrator explicitly enables it. (pleze note that this is made by Manus I qwit it long ago so dont cont this one as one of mine I hate ai in cond but love ai in other stuff)

> ARPOO is an **orchestrator**, not a replacement for the Linux or Windows kernel memory manager. Its default mode is observation, and it never changes host configuration unless management is expressly enabled.

## Capabilities

| Platform | Telemetry | Default behaviour | Optional managed control | Boot integration |
|---|---|---|---|---|
| Linux | `/proc/meminfo`, `/proc/loadavg`, `vm.swappiness` | Classifies physical-memory, commit, and swap headroom; writes JSON audit events. | Allow-listed `vm.swappiness` change only after opt-in and with root privileges. | systemd unit |
| Windows | `GlobalMemoryStatusEx` physical-memory and commit-limit data | Classifies physical-memory and commit headroom; writes JSON audit events. | None in v0.1. Page-file changes are recommendations only. | Start-at-boot Scheduled Task |

Linux zram provides compressed RAM-backed block devices that can be activated as swap, but ARPOO v0.1 deliberately treats zram lifecycle work as a recommendation rather than automatically creating or resizing zram devices. Doing so safely requires ownership of the distribution-specific swap lifecycle and careful error handling.[1] Windows telemetry is collected with the documented `GlobalMemoryStatusEx` API; ARPOO does not automatically change page-file settings because those are persistent administrative settings rather than a replacement for Windows memory management.[2] [3]

## Pressure policy

| State | Default condition | ARPOO outcome |
|---|---|---|
| **Healthy** | At least 30% physical memory free and, where commit is enforced, 25% commit headroom. | Preserve existing configuration. |
| **Elevated** | Below the physical-memory threshold or, where commit is enforced, below the commit threshold. | Emit a conservative memory-pressure recommendation. |
| **Critical** | Below 15% physical memory free or, where commit is enforced, 10% commit headroom. | Recommend pressure relief; Linux may request an allow-listed swappiness target only in manage mode. |

On Windows, commit headroom is evaluated. On Linux, ARPOO evaluates `CommitLimit` and `Committed_AS` as a pressure signal only with strict `vm.overcommit_memory=2`; the kernel's default heuristic mode (`0`) and always-overcommit mode (`1`) do not make that accounting a reliable immediate-pressure threshold.[5] These are configurable starting points rather than universal performance values. Test them with representative workloads before enabling management mode.

## Repository layout

```text
src/arpoo/                 Shared CLI, policy engine, audit logging, and platform adapters
config/                    Linux and Windows observe-mode configuration templates
services/linux/            systemd unit and installation script
services/windows/          PowerShell boot-task installer
tests/                     Unit tests
docs/                      Architecture and platform-interface research notes
```

## Quick start: diagnostic run

ARPOO has no runtime dependency beyond Python 3.11 or later.

```bash
git clone https://github.com/burgessisaac995-max/ARPOO.git
cd ARPOO
PYTHONPATH=src python3 -m arpoo --once --print-json
```

The diagnostic run defaults to observe mode and writes an audit event under `~/.local/state/arpoo/events.jsonl` unless a configuration file changes the log path.

## Linux installation

On a systemd-based Linux distribution, review `config/arpoo.linux.json` and then install as root:

```bash
sudo ./services/linux/install.sh
sudo systemctl status arpoo.service
```

The installer copies application files to `/opt/arpoo`, creates `/etc/arpoo/config.json` only when it does not already exist, and starts the `arpoo.service` boot-time service. The installed configuration starts in **observe** mode.

### Enabling Linux management mode

Only after validating telemetry and policy thresholds, set both fields in `/etc/arpoo/config.json`:

```json
{
  "mode": "manage",
  "linux": {
    "allow_swappiness_write": true,
    "min_swappiness": 10,
    "max_swappiness": 80
  }
}
```

Then restart the service:

```bash
sudo systemctl restart arpoo.service
```

ARPOO does not modify `vm.swappiness` until all of the following are true: management mode is active, `allow_swappiness_write` is true, the proposed value is within the configured range, and the process is running as root. Its systemd unit confines writable locations to its event-log directory and the specific kernel-tunable path used by the actuator.

## Windows installation

Run PowerShell as an administrator from a checked-out repository:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\services\windows\install.ps1
```

The installer copies ARPOO under `C:\Program Files\ARPOO`, copies the observe-mode configuration to `C:\ProgramData\ARPOO\config\config.json` when absent, and creates a `SYSTEM` start-at-boot scheduled task named **ARPOO Augmented RAM Paging Orchestrator**.

The Windows release is **telemetry and recommendation only**. If memory pressure is elevated or critical, examine application usage, the current commit limit, crash-dump requirements, and Windows’ own page-file guidance before changing page-file configuration.[4]

## Configuration

| Field | Meaning | Default |
|---|---|---|
| `mode` | `observe` records and recommends; `manage` permits configured Linux management actions. | `observe` |
| `interval_seconds` | Service polling period. | `30` |
| `log_file` | JSON Lines audit-event destination. | User state directory for CLI; system-specific path in templates. |
| `thresholds` | Ratios that classify pressure. | Healthy: 30% physical / 25% commit; critical: 15% physical / 10% commit. |
| `linux.allow_swappiness_write` | Explicit consent for Linux `vm.swappiness` writes. | `false` |
| `linux.min_swappiness` / `max_swappiness` | Hard range enforced by the actuator. | `10` / `80` |

## Audit events

Each evaluation emits a JSON Lines event containing the normalized snapshot, decision, explanation, target (if any), and action result. A typical result includes fields such as:

```json
{
  "decision": {
    "action": "conserve_memory",
    "reason": "Elevated memory pressure: physical free ratio 24.0%; commit headroom 45.0%.",
    "state": "elevated",
    "target_swappiness": 60
  },
  "action_result": {
    "changed": false,
    "message": "Observe mode is active; no host configuration was changed.",
    "status": "observed"
  }
}
```

## Validation

Run the included test suite from the repository root:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## Current boundaries

ARPOO v0.1 does not create swap files, create or resize zram devices, invoke OOM killers, terminate processes, disable the Windows page file, or modify Windows page-file configuration. Those high-impact controls require more system-specific design and testing than is appropriate for a safe default release.

## References

[1] [Linux kernel documentation: zram](https://docs.kernel.org/admin-guide/blockdev/zram.html)

[2] [Microsoft Learn: GlobalMemoryStatusEx function](https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/nf-sysinfoapi-globalmemorystatusex)

[3] [Microsoft Learn: Win32_PageFileSetting class](https://learn.microsoft.com/en-us/windows/win32/cimwin32prov/win32-pagefilesetting)

[4] [Microsoft Learn: Introduction to the page file](https://learn.microsoft.com/en-us/troubleshoot/windows-client/performance/introduction-to-the-page-file)

[5] [Linux kernel documentation: Overcommit Accounting](https://www.kernel.org/doc/html/v5.7/vm/overcommit-accounting.html)
