# ARPOO Architecture

## Purpose

ARPOO is an **Augmented RAM Paging Orchestrator**. It observes system-memory and swap pressure, produces explainable decisions, and can apply only operating-system-supported, explicitly enabled controls. It does **not** replace the Linux or Windows kernel pager.

## Safety Model

ARPOO runs in `observe` mode by default. In this mode it collects telemetry, calculates a pressure state, emits a recommendation, and never changes host configuration. `manage` mode may apply only allow-listed, reversible actions after an administrator has enabled the relevant platform capability.

Every decision contains its observed inputs, selected policy state, proposed action, and reason. Mutations are guarded by a dry-run default and are written to a structured audit log.

| Layer | Responsibility |
|---|---|
| CLI / service host | Starts a one-shot diagnostic or continuous daemon loop. |
| Platform probe | Collects memory, virtual-memory, swap, and platform-specific telemetry. |
| Policy engine | Maps normalized telemetry to `healthy`, `elevated`, or `critical` pressure states. |
| Planner | Selects a safe, allow-listed action and supplies an explanation. |
| Actuator | Executes or simulates a platform-specific action with privilege and capability checks. |
| Audit log | Records observations, decisions, and action results as newline-delimited JSON. |

## Linux Adapter

The Linux adapter reads `/proc/meminfo`, `/proc/loadavg`, and `/proc/sys/vm/swappiness`. Its initially supported managed control is `vm.swappiness`, written through `/proc/sys/vm/swappiness` only when `linux.allow_swappiness_write` is explicitly enabled and the process is privileged. A zram swap action is planned only as a recommendation in this initial release, because safely creating or resizing a swap device requires distribution-aware lifecycle ownership and deliberate administrator configuration.

## Windows Adapter

The Windows adapter uses `GlobalMemoryStatusEx` through `ctypes` for physical and virtual-memory status. It reports a `recommended` page-file strategy based on observed commit headroom. It does not modify page-file configuration automatically: Windows page-file settings are persistent administrative configuration and may require a restart. The Windows install asset registers a dedicated service account context through `sc.exe`; ARPOO itself remains in observe mode unless a future Windows actuator is expressly enabled.

## Interfaces

The `arpoo` CLI exposes `--once` for a single diagnostic report and the default continuous loop for service use. Configuration is read from JSON and can be overridden by command-line options. The durable event format is JSON Lines so it can be consumed by journald, Windows event-collection agents, or other log pipelines.

## Policy States

| State | Default condition | Default outcome |
|---|---|---|
| `healthy` | At least 30% physical memory free and, where enforced, at least 25% commit headroom. | Preserve current settings. |
| `elevated` | Less than 30% physical memory free or, where enforced, less than 25% commit headroom. | Recommend conservative swap behaviour and record a warning. |
| `critical` | Less than 15% physical memory free or, where enforced, less than 10% commit headroom. | Recommend pressure relief; Linux can raise swappiness only when explicitly authorised. |

On Linux, commit headroom is considered enforceable only in strict `vm.overcommit_memory=2` mode; under heuristic or always-overcommit modes it remains telemetry but is not a pressure trigger. The numeric thresholds are configuration defaults, not universal performance guidance. Operators must validate them against workload behavior before enabling management mode.
