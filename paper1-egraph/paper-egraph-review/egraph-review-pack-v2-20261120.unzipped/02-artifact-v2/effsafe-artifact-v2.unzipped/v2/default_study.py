"""Exploratory v2 reanalysis of every frozen default body, with distinct endpoint scopes."""
from collections import Counter, defaultdict
from fractions import Fraction
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"stage3"))
from capture import sha
from measure import inspect_body, readout, make_graph, decode_native, NATIVE
from extract import class_simple, min_fill_decomposition, solve, valid_tree, validate_witness

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def save(path, obj):
    path.write_text(json.dumps(obj, indent=2)+"\n", encoding="utf-8")

def study():
    raw_dir = ROOT/"stage3"
    reference = read(ROOT/"reference/region-index.json")
    rows = []
    diagnostics = ROOT/"v2-output"
    diagnostics.mkdir(exist_ok=True)
    groups = defaultdict(list)
    for r in reference:
        if r["mode"] == "default":
            groups[r["raw_snapshot"]].append(r)
    for filename, group in groups.items():
        path = raw_dir/filename
        raw = path.read_bytes()
        listed = read(path.parent/"capture.json")["snapshots"]
        assert sha(path) == next(v["sha256"] for v in listed if v["file"] == path.name)
        text = subprocess.run([NATIVE], input=raw, capture_output=True, check=True, timeout=20).stdout.decode()
        bodies, warnings, effects, by_class = readout(text)
        assert not warnings and set(bodies) == {r["body_root"] for r in group}
        for ref in group:
            body = ref["body_root"]
            cs, ops, ins = inspect_body(body, effects, by_class)
            assert sorted(ins["reasons"]) == ref["reasons"]
            exclusions = sorted(set(ins["reasons"]) - {"state_class_cycle","pure_multiple_effectful_operands"})
            row = {k:ref[k] for k in ("program_id","program","mode","snapshot","body_root","raw_snapshot")}
            row.update(raw_sha256=sha(path), original_flags=ref["reasons"], exclusions=exclusions)
            rows.append(row)
            if exclusions:
                row["status"]="outside"
                continue
            g, ids = make_graph(cs, ops, effects, body, scope="simple")
            t=perf_counter()
            bags, edges=min_fill_decomposition(g)
            valid_tree(g,bags,edges)
            row.update(width=max(map(len,bags))-1, decomposition_seconds=perf_counter()-t)
            attempts=[]
            for repeat in range(3):
                start=perf_counter()
                cert,stats=solve(g,(bags,edges))
                exact_s=perf_counter()-start
                if cert:
                    assert validate_witness(g,cert) >= 0 and class_simple(g,cert)
                start=perf_counter()
                native=subprocess.run([NATIVE,str(body)],input=raw,capture_output=True,check=True,timeout=20)
                native_s,witness=decode_native(native.stdout.decode(),g,ids)
                native_wall=perf_counter()-start
                trial={"exact_seconds":exact_s,"native_seconds":native_s,
                       "native_wall_with_validation_seconds":native_wall,"exact":cert,"tiger":witness}
                attempts.append(trial)
            prices=[(v["exact"]["cost"] if v["exact"] else None, v["tiger"]["cost"]) for v in attempts]
            assert len(set(prices))==1
            exact, tiger=prices[0]
            tg_simple=all(class_simple(g,v["tiger"]) for v in attempts)
            if tg_simple:
                assert exact is not None and Fraction(exact)<=Fraction(tiger)
            row.update(status="feasible" if exact is not None else "simple_infeasible",
                       exact=exact,tiger=tiger,tiger_simple=tg_simple,
                       exact_seconds=median(v["exact_seconds"] for v in attempts),
                       native_seconds=median(v["native_seconds"] for v in attempts),
                       native_wall_with_validation_seconds=median(v["native_wall_with_validation_seconds"] for v in attempts))
            label=f"{row['program_id']}-{row['snapshot']}-{body}.json"
            row["trial_file"]="trials/"+label
            (diagnostics/"trials").mkdir(exist_ok=True)
            save(diagnostics/row["trial_file"],{"input":g.to_dict(),"decomposition":{"bags":[sorted(b) for b in bags],"edges":edges},"trials":attempts})
    usable=[r for r in rows if r["status"]!="outside"]
    pairs=[r for r in usable if r["exact"] is not None]
    summary={"snapshots":len(groups),"bodies":len(rows),"admitted":len(usable),"simple_feasible":len(pairs),
             "programs_with_solution":len({r["program_id"] for r in pairs}),
             "widths":dict(sorted(Counter(r["width"] for r in usable).items())),
             "paired":len(pairs),"tiger_simple":sum(r["tiger_simple"] for r in pairs),
             "ties":sum(Fraction(r["exact"])==Fraction(r["tiger"]) for r in pairs),
             "exact_lower":sum(Fraction(r["exact"])<Fraction(r["tiger"]) for r in pairs),
             "exact_higher":sum(Fraction(r["exact"])>Fraction(r["tiger"]) for r in pairs),
             "median_ms":{k:1000*median(r[k] for r in pairs) for k in ("exact_seconds","native_seconds","decomposition_seconds","native_wall_with_validation_seconds")}}
    save(diagnostics/"simple-default.json",{"summary":summary,"rows":rows})
    print(json.dumps(summary),flush=True)

if __name__=="__main__":
    study()

