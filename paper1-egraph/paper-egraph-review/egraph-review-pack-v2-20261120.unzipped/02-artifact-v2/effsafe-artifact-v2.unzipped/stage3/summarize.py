"""Rebuild all preregistered aggregates and the per-region index from raw results."""
from collections import Counter
import csv
from fractions import Fraction
import json
from pathlib import Path
from statistics import median

from capture import HERE, MODES, frozen_plan, sha, write_json


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def stable_trials(trials):
    return (len(trials) == 3 and all(t["status"] == "ok" for t in trials)
            and all(t.get("cost") == trials[0].get("cost") for t in trials))


def region(meta, filename, raw_result):
    assert meta["raw_sha256"] == raw_result["raw_sha256"]
    decomp, exact, native = (raw_result.get(key, {}) for key in ("decomposition", "exact", "native"))
    observed = raw_result["applicable"]
    paired = (observed and stable_trials(exact) and stable_trials(native) and
              exact[0].get("cost") is not None and native[0].get("cost") is not None)
    row = {"program_id": raw_result["program_id"], "program": meta["program"],
           "mode": meta["mode"], "snapshot": meta["index"], "final_complete": meta["final_complete"],
           "body_root": raw_result["body_root"], "applicable": observed,
           "reasons": sorted(raw_result["reasons"]), "counts": raw_result["counts"],
           "width": decomp.get("width"), "paired": paired, "raw_snapshot": meta["raw_file"],
           "observation": filename.relative_to(HERE).as_posix()}
    if observed:
        row.update(decomposition_status=decomp["status"], exact_trials=len(exact), native_trials=len(native),
                   exact_status=exact[-1]["status"] if exact else "blocked_by_decomposition",
                   native_status=native[-1]["status"] if native else "not_run")
    if paired:
        x, n = Fraction(exact[0]["cost"]), Fraction(native[0]["cost"])
        assert n >= x
        row.update(exact_cost=str(x), native_cost=str(n), absolute_saving=str(n-x),
                   relative_saving=float((n-x)/n) if n else 0.0,
                   decomposition_seconds=decomp["seconds"],
                   exact_seconds=median(trial["seconds"] for trial in exact),
                   native_seconds=median(trial["seconds"] for trial in native),
                   exact_wall_seconds=median(trial["wall_seconds"] for trial in exact),
                   native_wall_seconds=median(trial["wall_seconds"] for trial in native))
    return row


def describe(pairs, key):
    q = [row[key] for row in pairs]
    return {"min": min(q), "median": median(q), "max": max(q)} if q else None


def strata(rows):
    applies = [r for r in rows if r["applicable"]]
    pairs = [r for r in applies if r["paired"]]
    saved = [r for r in pairs if Fraction(r["absolute_saving"]) > 0]
    hist = Counter(r["width"] for r in applies if r["width"] is not None)
    return {"regions": len(rows), "programs": len({r["program_id"] for r in rows}),
            "applicable": len(applies),
            "applicable_programs": len({r["program_id"] for r in applies}),
            "widths_verified": sum(hist.values()), "width_histogram": dict(sorted(hist.items())),
            "reasons_nonexclusive": dict(sorted(Counter(k for r in rows for k in r["reasons"]).items())),
            "paired": len(pairs), "positive": len(saved), "tied": len(pairs)-len(saved),
            "positive_programs": len({r["program_id"] for r in saved}),
            "absolute_saving": describe([{**r, "absfloat": float(Fraction(r["absolute_saving"]))}
                                         for r in pairs], "absfloat"),
            "relative_saving": describe(pairs, "relative_saving"),
            "positive_relative_saving": describe(saved, "relative_saving"),
            "exact_seconds": describe(pairs, "exact_seconds"),
            "native_seconds": describe(pairs, "native_seconds"),
            "decomposition_seconds": describe(pairs, "decomposition_seconds"),
            "exact_wall_seconds": describe(pairs, "exact_wall_seconds"),
            "native_wall_seconds": describe(pairs, "native_wall_seconds")}


def main():
    digest = frozen_plan()
    manifest = read(HERE/"corpus.json")
    assert manifest["prereg_sha256"] == digest
    assert not (HERE/"FIRST-DISCREPANCY.json").exists()
    rows, captures = [], []
    for program in manifest["programs"]:
        key = program["id"]
        assert sha(HERE/"raw"/key/"source.bril") == program["sha256"]
        for mode in MODES:
            folder = HERE/"raw"/key/mode
            cap = read(folder/"capture.json")
            capture = {"program_id": key, "program": program["path"], "mode": mode,
                       "exit_code": cap["exit_code"], "timed_out": cap["timed_out"],
                       "snapshots": len(cap["snapshots"]), "parsed_snapshots": 0, "regions": 0}
            for i, entry in enumerate(cap["snapshots"], 1):
                assert sha(folder/entry["file"]) == entry["sha256"]
                metadata = read(HERE/"observations"/key/mode/f"{i:02d}"/"snapshot.json")
                assert metadata["raw_sha256"] == entry["sha256"]
                if metadata["parse_status"]["status"] == "ok":
                    capture["parsed_snapshots"] += 1
                for rel in metadata["rows"]:
                    filename = HERE/rel
                    rows.append(region(metadata, filename, read(filename)))
                    capture["regions"] += 1
            captures.append(capture)
    summary = {"prereg_sha256": digest, "total_regions": len(rows),
               "programs_with_regions": len({r["program_id"] for r in rows}),
               "selected_programs": len(manifest["programs"]), "by_mode": {}}
    for mode in MODES:
        samples = [r for r in rows if r["mode"] == mode]
        collection = [r for r in captures if r["mode"] == mode]
        summary["by_mode"][mode] = {
            **strata(samples), "captures": len(collection),
            "full_captures_with_regions": sum(r["exit_code"] == 0 and r["regions"] > 0 for r in collection),
            "captured_programs_with_regions": sum(r["regions"] > 0 for r in collection),
            "snapshots": sum(r["snapshots"] for r in collection),
            "parsed_snapshots": sum(r["parsed_snapshots"] for r in collection),
        }
    default = [r for r in rows if r["mode"] == "default"]
    summary["default_by_snapshot"] = {str(i): strata([r for r in default if r["snapshot"] == i])
                                      for i in sorted({r["snapshot"] for r in default})}
    summary["default_completed_final"] = strata([r for r in default if r["final_complete"]])
    summary["programs"] = {
        p["id"]: {mode: strata([r for r in rows if r["program_id"] == p["id"] and r["mode"] == mode])
                  for mode in MODES}
        for p in manifest["programs"]}
    d = summary["by_mode"]["default"]
    positive_median = d["positive_relative_saving"]
    thresholds = {"default_coverage_at_least_50_percent":
                      d["regions"] > 0 and 2*d["applicable"] >= d["regions"],
                  "default_applicable_at_least_10_programs": d["applicable_programs"] >= 10,
                  "default_complete_at_least_80_percent":
                      5*d["full_captures_with_regions"] >= 4*d["captures"],
                  "default_paired_at_least_80_percent_of_applicable":
                      d["applicable"] > 0 and 5*d["paired"] >= 4*d["applicable"],
                  "default_positive_at_least_20_percent_of_all":
                      d["regions"] > 0 and 5*d["positive"] >= d["regions"],
                  "default_positive_at_least_3_programs": d["positive_programs"] >= 3,
                  "default_positive_median_saving_at_least_5_percent":
                      positive_median is not None and positive_median["median"] >= 0.05}
    minimum_sample = (summary["total_regions"] >= 30 and summary["programs_with_regions"] >= 10
                      and all(summary["by_mode"][mode]["regions"] > 0 for mode in MODES))
    summary["gate"] = {"minimum_sample": minimum_sample, **thresholds,
                       "tool_evidence_positioning": minimum_sample and all(thresholds.values())}
    write_json(HERE/"summary.json", summary)
    write_json(HERE/"region-index.json", rows)
    write_json(HERE/"captures.json", captures)
    columns = ["program_id", "program", "mode", "snapshot", "final_complete", "body_root", "applicable",
               "reasons", "width", "paired", "exact_cost", "native_cost", "absolute_saving",
               "relative_saving", "exact_seconds", "native_seconds", "decomposition_seconds",
               "raw_snapshot", "observation"]
    with (HERE/"regions.csv").open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows({**r, "reasons": ";".join(r["reasons"])} for r in rows)
    print(json.dumps({key: summary[key] for key in ("total_regions", "by_mode", "gate")}, indent=2))


if __name__ == "__main__":
    main()
