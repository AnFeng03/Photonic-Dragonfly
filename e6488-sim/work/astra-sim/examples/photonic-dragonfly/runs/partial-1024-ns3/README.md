# Interrupted full 1,024-rank ns-3 run

This folder preserves outputs from an earlier full-size ns-3 attempt that was
stopped before ASTRA reported completion. Treat its flow data and graph as
partial, not final results. The partial run recorded 175,584 flows.

The generated topology/configuration and output files are retained under
`results/` for reference. Use `runs/full-1024-ns3/run.sh` for a fresh run; it
writes to a separate results directory and does not overwrite this archive.
