# Legacy radix-128 analytical 1,024-rank run

This retains the earlier analytical configuration and is not the current
radix-64 photonic/electrical ns-3 comparison.

Run inside the course container from `/work/astra-sim`:

```bash
bash examples/photonic-dragonfly/runs/analytical-1024/run.sh
```

This uses ASTRA's analytical congestion-unaware backend with the 1,024-rank
default synthetic workload. It is a useful quick comparison, but it does not
simulate packet-level contention and should not be compared as if it were the
same backend as ns-3.

Configuration, logs, and plots are kept under this directory's `results/`.
The previously generated `training_256MiB` log and completion plot are retained
there as historical output.
