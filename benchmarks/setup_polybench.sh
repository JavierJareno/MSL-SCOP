#!/usr/bin/env bash
# Copy the PolyBench input (benchmarks/polybench) to every folder where the PolyBench
# experiments expect it. Each copy also receives the temporary files (optimized_*.bc,
# exec_*.o) of the runs launched from that folder, so the copies are not shared.
set -euo pipefail
cd "$(dirname "$0")/.."

src=benchmarks/polybench
for dst in experiments/polybench/metameric/polybench \
           experiments/polybench/metameric/polybench_NSGA \
           experiments/polybench/metameric/polybench_MOCELL \
           experiments/polybench/ge_1pass_sbx/polybench \
           experiments/polybench/ge_block/polybench \
           experiments/polybench/remeasurement/polybench; do
    mkdir -p "$dst"
    cp "$src"/*.c "$src"/*.h "$src"/polybench_small.bc "$src"/original_merged_generator.sh "$dst"/
    echo "copied to $dst"
done
