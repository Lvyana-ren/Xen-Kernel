# Xen-Kernel branch 17 — OPLUS integration reference

## Source snapshot
- Donor branch: `OxygenOS-OPLUS-Audit`
- Donor head at integration: `ada8edbf557f1adcd0e596830532a8097f738d7d`
- OPLUS import commit: `30da9e0441f5ae893b88385ab8bb6bf76e1465f4`
- Kbuild wiring commit: `2d9b355a0d9507a73f0d780851575a95572860fc`
- Vendor hook export commit: `0824037b49031e7f40cfd28aa9e26939b63778fa`
- Successful donor build: [Actions run #43745331087](https://github.com/Lvyana-ren/Xen-Kernel/actions/runs/43745331087), 2026-11-15, commit `ada8edbf557f1adcd0e596830532a8097f738d7d`.

## Imported source groups
The 13 OPLUS groups: Binder Strategy, Bootprof, Devinfo, Dump Reason,
Force Shutdown, Frame Boost, Midas, Process Reclaim, Project, Sched Info,
Shutdown Detect, Storage, and VNet. Supporting OPLUS headers and Android
vendor hook definitions/exports are included.

## Compatibility wiring
- `drivers/Kconfig` sources `drivers/oplus/Kconfig`.
- `drivers/Makefile` builds the OPLUS directory.
- Android Kconfig/Makefile exposes and builds `ANDROID_VENDOR_HOOKS`.
- The donor's 4.14 devfreq implementation carries its governor lookup,
  deferred-probe, and cleanup fixes.
- Xen Core proc identity is included via `fs/proc/Makefile`.

## Branch 17 preservation decisions
- `kernel/sys.c` remains branch 17's A17 BPF implementation and opt-in
  fake uname release `5.15.706`; the donor's older `5.10.239` spoof is not used.
- `drivers/gpu/msm/kgsl.c` remains branch 17's Xen KGSL implementation,
  including its GPU memory tracepoint and GPU tuning path.
- `arch/arm64/configs/vayu_defconfig` remains the A17/BPF default.
- Existing branch 17 changes outside the OPLUS dependency surface are retained.

## Build profile
OPLUS source is present behind `CONFIG_OPLUS_FEATURES`. The OxygenOS
profile uses `vayu_oxygenos_defconfig` and enables OPLUS features; the
normal A17 profile remains selectable separately in the workflow.

## Evidence
The donor snapshot compiled Image and Vayu DTB/DTBO successfully. This is
build evidence only; it does not establish runtime correctness or OOS boot
validation for branch 17. Branch 17 must be rebuilt and device-tested after
this port.
