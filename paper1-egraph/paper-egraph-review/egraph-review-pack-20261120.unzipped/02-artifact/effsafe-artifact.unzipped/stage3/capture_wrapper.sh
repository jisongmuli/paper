#!/bin/bash
set -uo pipefail
capture_dir=${EGGCC_CAPTURE_DIR:?}
counter=1
while [[ -e "$capture_dir/roundtrip-$(printf '%04d' "$counter").json" ]]; do
    counter=$((counter+1))
done
capture="$capture_dir/roundtrip-$(printf '%04d' "$counter").json"
tee "$capture.part" | /build/eggcc/target/debug/tiger "$@"
status=("${PIPESTATUS[@]}")
mv -- "$capture.part" "$capture"
exit "${status[1]}"
