// SPDX-License-Identifier: GPL-2.0
/*
 * Minimal Android BPF tracepoint compatibility for kernels built without
 * CONFIG_BPF_EVENTS. This supplies TRACEPOINT, RAW_TRACEPOINT,
 * RAW_TRACEPOINT_WRITABLE and TRACING verifier/program-op stubs only;
 * it does not implement KPROBE or PERF_EVENT infrastructure.
 */
#include <linux/bpf.h>
#include <linux/filter.h>
#include <linux/module.h>

/*
 * RE404 Android 17 BPF tracepoint export set.
 *
 * This vayu 4.14 tree uses upstream event names rather than the prefixed
 * names used by the RE404 tree:
 *   mm_vmscan_*  -> vmscan_mm_vmscan_*
 *   mark_victim  -> oom_mark_victim
 *   cpu_frequency -> power_cpu_frequency
 *   sched_cpu_util -> scheduler_sched_cpu_util
 */
#include <trace/events/sched.h>
#include <trace/events/vmscan.h>
#include <trace/events/oom.h>
#include <trace/events/power.h>

#define CREATE_TRACE_POINTS
#include <trace/events/gpu_mem.h>

/* Scheduler */
EXPORT_TRACEPOINT_SYMBOL(sched_process_exit);
EXPORT_TRACEPOINT_SYMBOL(sched_process_fork);
EXPORT_TRACEPOINT_SYMBOL(sched_switch);
EXPORT_TRACEPOINT_SYMBOL(sched_cpu_util);

/* VM reclaim / kswapd */
EXPORT_TRACEPOINT_SYMBOL(mm_vmscan_direct_reclaim_begin);
EXPORT_TRACEPOINT_SYMBOL(mm_vmscan_direct_reclaim_end);
EXPORT_TRACEPOINT_SYMBOL(mm_vmscan_kswapd_sleep);
EXPORT_TRACEPOINT_SYMBOL(mm_vmscan_kswapd_wake);

/* OOM */
EXPORT_TRACEPOINT_SYMBOL(mark_victim);

/* CPU frequency */
EXPORT_TRACEPOINT_SYMBOL(cpu_frequency);
EXPORT_TRACEPOINT_SYMBOL(cpu_frequency_limits);

/* GPU memory */
EXPORT_TRACEPOINT_SYMBOL(gpu_mem_total);

#ifndef CONFIG_BPF_EVENTS
static const struct bpf_func_proto *
tp_stub_func_proto(enum bpf_func_id func_id, const struct bpf_prog *prog)
{
	return bpf_base_func_proto(func_id);
}

static bool tp_stub_is_valid_access(int off, int size,
				    enum bpf_access_type type,
				    const struct bpf_prog *prog,
				    struct bpf_insn_access_aux *info)
{
	if (type != BPF_READ || size <= 0 || size > sizeof(u64))
		return false;
	if (off < 0 || off > 2048 - size)
		return false;
	if (off % size)
		return false;

	return true;
}

const struct bpf_prog_ops tracepoint_prog_ops = {
};

const struct bpf_verifier_ops tracepoint_verifier_ops = {
	.get_func_proto = tp_stub_func_proto,
	.is_valid_access = tp_stub_is_valid_access,
};

const struct bpf_prog_ops raw_tracepoint_prog_ops = {
};

const struct bpf_verifier_ops raw_tracepoint_verifier_ops = {
	.get_func_proto = tp_stub_func_proto,
	.is_valid_access = tp_stub_is_valid_access,
};

const struct bpf_prog_ops raw_tracepoint_writable_prog_ops = {
};

const struct bpf_verifier_ops raw_tracepoint_writable_verifier_ops = {
	.get_func_proto = tp_stub_func_proto,
	.is_valid_access = tp_stub_is_valid_access,
};

const struct bpf_prog_ops tracing_prog_ops = {
};

const struct bpf_verifier_ops tracing_verifier_ops = {
	.get_func_proto = tp_stub_func_proto,
	.is_valid_access = tp_stub_is_valid_access,
};

const struct bpf_func_proto * __weak bpf_tracing_func_proto(
		enum bpf_func_id func_id, const struct bpf_prog *prog)
{
	return NULL;
}

const struct bpf_func_proto * __weak tracing_prog_func_proto(
		enum bpf_func_id func_id, const struct bpf_prog *prog)
{
	return NULL;
}
#endif /* !CONFIG_BPF_EVENTS */
