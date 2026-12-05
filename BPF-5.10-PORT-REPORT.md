# BPF 5.10 Compatibility Port — Xen-Kernel 4.14

## Scope

Target: `Lvyana-ren/Xen-Kernel`, branch `5.10`.

Reference: `OOS-COS-For-Vayu/kernel_vayu_sm8150`, branch `oos-miniBpf515`.

This is a compatibility port against the donor's BPF implementation, not a wholesale replacement of Xen's 4.14 kernel infrastructure. The donor branch name indicates a 5.15-oriented BPF tree; donor-only changes that depend on 5.15 APIs must not be copied into the 4.14 target without their dependencies.

## Findings

- The target already contains the BPF core implementation and nearly the entire donor `kernel/bpf/` file set.
- A file-level comparison found 35 same-content BPF source/header files. The remaining differences are limited to the BPF Makefile, task storage, cpumap, devmap, disasm header, syscall, and preload directory metadata, plus the target-only `tp_stub.c`.
- The target's `kernel/trace/Makefile` builds `bpf_trace.o`, and `kernel/trace/bpf_trace.c` includes `bpf_trace.h`; that header was missing from the target but present in the donor. The missing tracepoint header has now been added.
- The target vayu defconfig enables `CONFIG_BPF`, `CONFIG_BPF_SYSCALL`, `CONFIG_CGROUP_BPF`, `CONFIG_BPF_JIT`, `CONFIG_BPF_JIT_ALWAYS_ON`, `CONFIG_BPF_EVENTS`, `CONFIG_NET_CLS_BPF`, and `CONFIG_NET_ACT_BPF`. It currently disables `CONFIG_DEBUG_INFO_BTF` and `CONFIG_KPROBES`.

## Xen-specific compatibility adaptations intentionally preserved

1. `kernel/bpf/syscall.c` uses `kvmemdup_bpfptr()` rather than donor `vmemdup_user()`. This preserves the kernel/userspace tagged BPF pointer handling provided by Xen's `bpfptr_t` API.
2. `kernel/bpf/bpf_task_storage.c` declares `btf_task_struct_ids[]` for the target's BTF ID resolution path. This declaration is retained.
3. `kernel/bpf/cpumap.c` and `kernel/bpf/devmap.c` use the target's pointer exchange forms. The donor's `unrcu_pointer()` helper is explicitly marked as introduced in 5.15 and is absent from the target's `include/linux/rcupdate.h`; importing those donor expressions directly would fail to compile.
4. `net/core/filter.c` retains the target's XDP redirect tracepoint call signature. The donor uses a newer signature carrying map type and map ID; this requires a coordinated tracepoint definition/consumer migration and is not a safe isolated copy.
5. cgroup and netprio differences are tied to the target's older cgroup object layout. They are not overwritten with donor expressions such as `css->cgroup->id`.

## Changes made

- Added `kernel/trace/bpf_trace.h` from the donor. This supplies the `bpf_trace_printk` trace event definition required by the already-built `bpf_trace.o` object.

## Validation status

- Repository tree and file-level comparison: completed.
- Defconfig dependency review: completed.
- `git diff --check`: not run in a local checkout because the execution environment cannot resolve GitHub for a full source clone.
- Kernel compile / GitHub Actions: not run. The available GitHub integration in this session can inspect repository content and create commits, but cannot dispatch a new workflow run.

## Next compile gate

Build the exact `5.10` branch with `vayu_defconfig`. If the build fails, resolve errors in dependency order rather than importing the donor's 5.15-only RCU/cgroup/networking changes wholesale. Do not flash until the build completes and the resulting boot image is tested on-device.
