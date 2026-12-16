"""Reproduce Tables IV, V and VII from the ELEN 6488 repository.
Run python3 analyze_dragonfly.py /path/to/e6488-sim. No third-party packages.
"""
import json
import re
import sys
from pathlib import Path

def only(paths):
    (path,) = list(paths)
    return path

def analyze(root):
    astra = root / "work/astra-sim"
    runs = astra / "examples/photonic-dragonfly/runs"
    manifest = json.loads((astra / "workloads/synthetic_transformer_1024/manifest.json").read_text())
    compute = [sum(row) * 1000 for row in manifest["rank_compute_micros"]]
    bound = max(compute)
    print("Longest compute chain (cycles)", bound, "rank", compute.index(bound))
    for a, case in [(2, "multirouter"), (16, "a16")]:
        for fabric in ["synthetic-transformer", "electrical-dragonfly"]:
            result = only((runs / f"{fabric}-1024-radix64-{case}-ns3/results").glob("report*"))
            topology = only((result / "config/ns3").glob("*topology.txt"))
            edges = {tuple(sorted(map(int, line.split()[:2]))) for line in topology.read_text().splitlines()[2:]}
            expected = {(i, 1024+i//32) for i in range(1024)}
            expected.update((i,j) for i in range(1024,1056) for j in range(i+1,1056))
            assert edges == expected, topology
            log = only((result / "ns3").glob("*.log")).read_text()
            def counters(name):
                matches = re.findall(r"sys\[(\d+)\], " + name + r" time: (\d+)", log)
                return {int(rank): int(value) for rank, value in matches}
            wall = counters("Wall")
            assert len(wall) == 1024 and counters("GPU")[21] == bound
            last = max(wall, key=wall.get)
            end = wall[last]
            print(f"\na={a} {fabric}: last={last}, T={end}, H={end-bound}, H/T={(end-bound)/end:.3%}")
            flows = payload = cross = remote = largest = 0
            with (result / "ns3/backend-output/flow_completion.txt").open() as stream:
                for line in stream:
                    src, dst, _, _, size, _, _, _ = line.split()
                    # The middle two octets encode the endpoint index.
                    x, y = [(int(ip, 16) >> 8) & 65535 for ip in (src, dst)]
                    assert max(x,y) < 1024
                    size = int(size)
                    flows += 1
                    payload += size
                    if size >= 256*1024:
                        assert x//32 == y//32
                    if x//(32*a) != y//(32*a):
                        cross += 1
                        remote += size
                        largest = max(largest, size)
            print(f"Cross-group flows {cross}/{flows} ({cross/flows:.2%})")
            print(f"Cross-group MiB {remote/2**20:g}/{payload/2**20:g} ({remote/payload:.3%}), max {largest/1024:g} KiB")

if __name__ == "__main__":
    analyze(Path(sys.argv[1] if len(sys.argv)>1 else "."))
