"""Re-run the manuscript checks from fresh output directories."""
from collections import Counter
import json
import os
from pathlib import Path
from statistics import mean
import subprocess
import sys
import tempfile

import networkx
import numpy
import scipy
import z3

ROOT = Path(__file__).resolve().parent
TIGER = ROOT/"vendor"/"tiger"
UNITS = ("egraphin", "greedy", "json2egraphin", "ilp", "time_ilp",
         "regionalize", "statewalkdp", "tiger", "toegglog", "debug")


def invoke(*args, **kwargs):
    subprocess.run([str(x) for x in args], cwd=ROOT, check=True, **kwargs)


def checked(condition, message):
    if not condition:
        raise RuntimeError(message)


def data(path):
    return json.loads((ROOT/path).read_text(encoding="utf-8"))


def records(path, fields):
    return [tuple(row[p] for p in fields) for row in data(path)]


def compile_tiger(adapter, dest):
    invoke("g++", "-std=c++17", "-O3", "-DEMIT_JSON", "-I", TIGER, ROOT/adapter,
           *(TIGER/f"{unit}.cpp" for unit in UNITS), "-o", dest)


def main():
    forbidden = ("stage2/small-results.json", "stage2/medium-results.json", "stage3/observations")
    checked(not any((ROOT/path).exists() for path in forbidden),
            "Start from a fresh extraction of the artifact or a fresh container.")
    print("ENV", sys.version.split()[0], "networkx", networkx.__version__, "numpy", numpy.__version__,
          "scipy", scipy.__version__, "z3", z3.get_version_string())
    invoke(sys.executable, "stage2/run_checks.py", "small")
    keys = ("case", "corpus", "cost")
    small = records("stage2/small-results.json", keys)
    checked(small == records("reference/small-results.json", keys), "small case-by-case mismatch")
    counts = Counter(row[1] for row in small)
    checked(counts == {"probe": 32, "random": 512}, "small corpus sizes changed")
    print("PASS", "512/512 random and 32/32 fixed, exhaustive enumeration and Z3")
    invoke(sys.executable, "stage2/run_checks.py", "medium")
    keys = ("case", "enodes", "copied_value", "ilp_cost")
    medium = records("stage2/medium-results.json", keys)
    checked(len(medium) == 12 and all(exact == ilp for _, _, exact, ilp in medium)
            and medium == records("reference/medium-results.json", keys), "ILP case-by-case mismatch")
    print("PASS", "12/12 independent MILP objectives")
    invoke(sys.executable, "probe/check_separation.py")
    invoke(sys.executable, "stage2/paper_statewalk_separation.py")

    compile_tiger("stage3/native.cpp", Path("/tmp/tiger-stage3"))
    invoke(sys.executable, "stage3/measure.py", "study")
    invoke(sys.executable, "stage3/summarize.py")
    keys = ("program_id", "mode", "snapshot", "body_root", "applicable", "reasons", "width",
            "paired", "raw_snapshot")
    rows = records("stage3/region-index.json", keys)
    checked(rows == records("reference/region-index.json", keys), "raw region replay differs")
    replay = data("stage3/summary.json")
    for mode, target in (("roundtrip", (26, 9, 9, 24)), ("default", (78, 0, 0, 72))):
        row = replay["by_mode"][mode]
        observed = tuple(row[x] for x in ("regions", "applicable", "paired", "snapshots"))
        checked(observed == target, ("unexpected mode aggregate", mode, observed))
    expected = data("reference/summary.json")
    checked(replay["total_regions"] == 104 and replay["programs_with_regions"] == 24
            and replay["by_mode"]["roundtrip"]["tied"] == 9
            and replay["by_mode"]["roundtrip"]["width_histogram"] == {"1": 4, "2": 2, "3": 2, "4": 1}
            and replay["by_mode"]["default"]["reasons_nonexclusive"]["state_class_cycle"] == 78
            and replay["gate"] == expected["gate"], "region aggregate differs")
    print("PASS", "104 raw region observations; roundtrip 9/26 applicable; default 0/78")

    with tempfile.TemporaryDirectory(prefix="effsafe-native-") as work:
        runner = Path(work)/"tiger-reference"
        compile_tiger("stage2/tiger_reference.cpp", runner)
        invoke(sys.executable, "stage2/run_native.py", "quality",
               env={**os.environ, "EFFSAFE_TIGER_BIN": str(runner)})
    keys = ("id", "optimum", "native_cost", "gap")
    quality = records("stage2/statewalk-quality.json", keys)
    percent = mean(row["percent_gap"] for row in data("stage2/statewalk-quality.json"))
    checked(len(quality) == 48 and quality == records("reference/statewalk-quality.json", keys)
            and sum(gap != "0" for _, _, _, gap in quality) == 42
            and round(percent, 2) == 8.45, "synthetic native comparison differs")
    print("PASS", "48 synthetic native comparisons, average relative gap 8.45%")
    verify_dir = Path("/tmp")
    for opt in ((), ("--proof",)):
        out = verify_dir/("effsafe-full.json" if opt else "effsafe-dag.json")
        invoke(sys.executable, "stage2/cli.py", "solve", "stage2/example-input.json",
               "--decomposition", "stage2/example-decomposition.json", "--out", out, *opt)
        invoke(sys.executable, "stage2/cli.py", "verify", "stage2/example-input.json", out)
    for script in ("revisit", "regressions", "separation", "default_study"):
        invoke(sys.executable, f"v2/{script}.py")
    fresh = data("v2-output/simple-default.json")
    frozen = data("reference/v2/simple-default.json")
    fields = ("raw_sha256", "body_root", "exclusions", "status", "width", "exact", "tiger", "tiger_simple")
    checked([[r.get(k) for k in fields] for r in fresh["rows"]] ==
            [[r.get(k) for k in fields] for r in frozen["rows"]], "new-scope per-body replay mismatch")
    summary = fresh["summary"]
    checked((summary["bodies"], summary["admitted"], summary["simple_feasible"], summary["ties"]) ==
            (78, 29, 29, 29), "new-scope total mismatch")
    checked(summary["widths"] == {"2":11, "3":16, "4":1, "5":1}, "new-scope width mismatch")
    print("PASS 29/78 simple feasible, 29/29 Tiger ties, class-simple Tiger witnesses")
    invoke(sys.executable, "v3/release_checks.py")
    print("ALL REPRODUCTION CHECKS PASSED")


if __name__ == "__main__":
    main()
