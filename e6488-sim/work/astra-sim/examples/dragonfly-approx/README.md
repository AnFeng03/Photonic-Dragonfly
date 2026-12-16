# 1,024-GPU Dragonfly approximation

This keeps the first two-level ASTRA approximation: fully connected groups of
128 NPUs, joined by a switch dimension. It does not model optical path loss or
circuit reconfiguration.

The default workload is a synthetic training iteration with 100 ms of compute
and eight 32 MiB gradient all-reduces (256 MiB per NPU total). That is a larger
network stress case, not an actual AXLearn trace. The earlier 1 MB all-reduce
remains available as a smoke test with the `generate_trace.sh` helper.

Run inside the container from `/work/astra-sim`:

```bash
bash examples/dragonfly-approx/run.sh
```

For the original 1 MB smoke test instead, generate its trace and pass the
prefix explicitly:

```bash
bash examples/dragonfly-approx/generate_trace.sh
WORKLOAD=/work/astra-sim/workloads/dragonfly_1024_allreduce/all_reduce/1024npus_1MB/all_reduce \
  bash examples/dragonfly-approx/run.sh
```

Both this example and `photonic-dragonfly` use the same halving/doubling
collective implementation for a fairer network comparison. Results are saved
in this folder's `results/` directory.
