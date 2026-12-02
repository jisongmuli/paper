"""Measure every registered body-root observation and retain resumable raw records."""
import argparse
from collections import defaultdict
from fractions import Fraction
from graphlib import CycleError, TopologicalSorter
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter

from capture import HERE, MODES, ROOT, frozen_plan, sha, write_json

sys.path.insert(0, str(ROOT/"stage2"))
from extract import Graph, Node, actual_walk, min_fill_decomposition, solve, valid_tree, validate_witness

NATIVE = "/tmp/tiger-stage3"
RAW = HERE/"raw"
TIME_LIMIT = 20


def measured(command, stdin=None):
    t0 = perf_counter()
    proc = subprocess.run(["timeout", "--kill-after=1s", f"{TIME_LIMIT}s", *command],
                          input=stdin, capture_output=True)
    wall = perf_counter() - t0
    output = proc.stdout.decode("utf-8", errors="replace")
    diagnostic = proc.stderr.decode("utf-8", errors="replace")
    status = "ok" if proc.returncode == 0 else (
        "timeout" if proc.returncode == 124 else
        "killed" if proc.returncode == 137 else "error")
    return {"status": status, "exit_code": proc.returncode, "wall_seconds": wall,
            "stderr": diagnostic}, output


def readout(output):
    roots, warnings, effect, by_class = [], [], {}, defaultdict(list)
    for line in output.splitlines():
        opcode, *fields = line.split()
        if opcode == "ROOT":
            roots.append(int(fields[0]))
        elif opcode == "WRAPPER_WITHOUT_BODY":
            warnings.append(int(fields[0]))
        elif opcode == "CLASS":
            effect[int(fields[0])] = {"0": False, "1": True}[fields[1]]
        elif opcode == "CAND":
            c, i, cost = map(int, fields[:3])
            symbol = bytes.fromhex(fields[3]).decode("utf-8")
            children = tuple(map(int, fields[4:]))
            by_class[c].append((i, cost, symbol, children))
        else:
            raise ValueError(f"unexpected native output {line!r}")
    if not roots or len(roots) != len(set(roots)):
        raise ValueError("no distinct native function bodies")
    return roots, warnings, effect, by_class


def find_cycle(edges):
    if not edges:
        return None
    visits = TopologicalSorter()
    for owner, child, _, _ in edges:
        visits.add(owner, child)
    try:
        tuple(visits.static_order())
    except CycleError as error:
        cycle = list(reversed(error.args[1]))
        return [next([u, v, node, argument] for u, v, node, argument in edges
                     if (u, v) == (owner, child))
                for owner, child in zip(cycle, cycle[1:])]
    return None


def inspect_body(body, effect, by_class):
    todo, classes = [body], set()
    while todo:
        c = todo.pop()
        if c not in classes:
            classes.add(c)
            for _, _, _, children in by_class[c]:
                todo.extend(children)
    counts = {"classes": len(classes), "effectful_classes": sum(effect[c] for c in classes),
              "enodes": 0, "positions": 0}
    violations, witnesses = defaultdict(list), set()
    candidates, state_edges, pure_edges, unavailable = [], [], [], []
    signature_owner = {}
    if not effect[body]:
        violations["root_not_effectful"].append(body)
    for c in sorted(classes):
        if not by_class[c]:
            violations["empty_class"].append(c)
        for i, cost, symbol, children in by_class[c]:
            counts["enodes"] += 1
            counts["positions"] += len(children)
            tag = [c, i]
            signature = (symbol, children)
            previous = signature_owner.setdefault(signature, tag)
            if previous != tag:
                violations["hashcons_collision"].append([previous, tag, symbol, list(children)])
            if cost < 0:
                violations["negative_cost"].append(tag)
            eargs = [(j, child) for j, child in enumerate(children) if effect[child]]
            if symbol == "Arg":
                if not effect[c] or children:
                    violations["invalid_arg"].append(tag)
            elif effect[c] and not eargs:
                unavailable.append(tag)
            if len(eargs) > 1:
                if effect[c]:
                    violations["crosses_subregion_boundary"].append([tag, eargs])
                    violations["multiple_state_inputs"].append([tag, eargs])
                else:
                    violations["pure_multiple_effectful_operands"].append([tag, eargs])
            if effect[c] and symbol != "Arg" and len(eargs) == 1:
                j, child = eargs[0]
                state_edges.append((c, child, i, j))
            if not effect[c]:
                if eargs:
                    witnesses.add(c)
                pure_edges.extend((c, child, i, j) for j, child in enumerate(children)
                                  if not effect[child])
            candidates.append((c, i, cost, symbol, children))
    cycle = find_cycle(state_edges)
    if cycle:
        violations["state_class_cycle"].append(cycle)
    inspection = {"counts": counts, "reasons": dict(violations), "applicable": not violations,
                  "state_edges": len(state_edges), "state_classes_cycle": cycle,
                  "pure_only_class_cycle": find_cycle(pure_edges),
                  "pure_value_read_classes": sorted(witnesses),
                  "unselectable_nonarg_effectful_leaves": unavailable}
    return sorted(classes), candidates, inspection


def make_graph(roots, candidates, effect, body, *, scope="global"):
    ids = {old: new for new, old in enumerate(roots)}
    node_ids = {(c, i): k for k, (c, i, _, _, _) in enumerate(candidates)}
    nodes = [Node(ids[c], symbol, tuple(ids[x] for x in args), Fraction(cost))
             for c, _, cost, symbol, args in candidates]
    return Graph([effect[c] for c in roots], nodes, ids[body], scope=scope), node_ids


def decode_native(output, graph, ids):
    elapsed = None
    from_native, nodes, mapped = [], [], {}
    for line in output.splitlines():
        op, *fields = line.split()
        if op == "SECONDS":
            elapsed = float(fields[0])
        elif op == "TERM":
            c, local, *args = map(int, fields)
            node = ids[c, local]
            if any(i < 0 or i >= len(from_native) for i in args):
                raise ValueError("native output is not topologically ordered")
            children = tuple(from_native[i] for i in args)
            key = (node, children)
            if key not in mapped:
                mapped[key] = len(nodes)
                nodes.append({"enode": node, "children": list(children)})
            from_native.append(mapped[key])
        else:
            raise ValueError(f"unexpected native extraction line {line!r}")
    if elapsed is None or not from_native:
        raise ValueError("native extraction is missing its root or timing")
    root = from_native[-1]
    reachable, todo = set(), [root]
    while todo:
        i = todo.pop()
        if i not in reachable:
            reachable.add(i)
            todo.extend(nodes[i]["children"])
    order = sorted(reachable)
    rename = {old: new for new, old in enumerate(order)}
    nodes = [{"enode": nodes[i]["enode"], "children": [rename[c] for c in nodes[i]["children"]]}
             for i in order]
    root = rename[root]
    cost = sum((graph.nodes[n["enode"]].weight for n in nodes), Fraction(0))
    cert = {"version": 1, "kind": "feasible", "root": root, "nodes": nodes,
            "cost": str(cost), "statewalk": actual_walk(graph, nodes, root)}
    validate_witness(graph, cert)
    return elapsed, cert


def worker(kind, graph_path, decomp_path):
    data = json.loads(graph_path.read_text())
    graph = Graph.from_dict(data)
    if kind == "decompose":
        start = perf_counter()
        bags, edges = min_fill_decomposition(graph)
        valid_tree(graph, bags, edges)
        elapsed = perf_counter()-start
        write_json(decomp_path, {"bags": [sorted(b) for b in bags], "edges": edges})
        return {"seconds": elapsed, "width": max(map(len, bags))-1, "bags": len(bags)}
    decomp = json.loads(decomp_path.read_text())
    td = ([set(b) for b in decomp["bags"]], [tuple(e) for e in decomp["edges"]])
    start = perf_counter()
    result, stats = solve(graph, td)
    if result is not None:
        validate_witness(graph, result)
    return {"seconds": perf_counter()-start, "answer": result, "dp": stats}


def call_worker(kind, graph_path, decomp_path):
    status, output = measured([sys.executable, str(Path(__file__)), kind,
                               str(graph_path), str(decomp_path)])
    if status["status"] == "ok":
        status.update(json.loads(output))
    elif output:
        status["stdout"] = output
    return status


def checked_measurement(obs_dir, raw, graph, ids, body):
    graph_path, tree_path = obs_dir/"input.json", obs_dir/"decomposition.json"
    write_json(graph_path, graph.to_dict())
    write_json(obs_dir/"native-id-map.json",
               [{"class": c, "candidate": i, "enode": node_id} for (c, i), node_id in ids.items()])
    split = call_worker("decompose", graph_path, tree_path)
    exact, native = [], []
    if split["status"] == "ok":
        for i in range(1, 4):
            row = call_worker("exact", graph_path, tree_path)
            if "answer" in row:
                cert = row.pop("answer")
                row["verdict"] = "feasible" if cert else "unsat"
                row["cost"] = cert["cost"] if cert else None
                if cert:
                    write_json(obs_dir/f"exact-witness-{i}.json", cert)
            exact.append(row)
            if row["status"] != "ok":
                break
    for i in range(1, 4):
        row, out = measured([NATIVE, str(body)], raw)
        (obs_dir/f"native-output-{i}.txt").write_text(out, encoding="utf-8")
        if row["status"] == "ok":
            try:
                row["seconds"], cert = decode_native(out, graph, ids)
                row["cost"] = cert["cost"]
                write_json(obs_dir/f"native-witness-{i}.json", cert)
            except (ValueError, IndexError, KeyError) as exc:
                row.update(status="invalid_witness", diagnostic=str(exc))
        native.append(row)
        if row["status"] != "ok":
            break
        native_cost = Fraction(row["cost"])
        for exp in exact:
            if exp.get("verdict") == "unsat" or (exp.get("cost") is not None
                                                and native_cost < Fraction(exp["cost"])):
                record = {"observation": str(obs_dir), "exact": exp, "native": row}
                write_json(HERE/"FIRST-DISCREPANCY.json", record)
                raise RuntimeError(f"verified Tiger witness contradicts exact result: {record}")
    return {"decomposition": split, "exact": exact, "native": native}


def study():
    digest = frozen_plan()
    manifest = json.loads((HERE/"corpus.json").read_text(encoding="utf-8"))
    if manifest["prereg_sha256"] != digest or (HERE/"FIRST-DISCREPANCY.json").exists():
        raise RuntimeError("incorrect manifest or existing discrepancy stop record")
    obs_base = HERE/"observations"
    obs_base.mkdir(exist_ok=True)
    for row in manifest["programs"]:
        for mode in MODES:
            folder = RAW/row["id"]/mode
            cap = json.loads((folder/"capture.json").read_text())
            for index, snap in enumerate(cap["snapshots"], 1):
                filename = folder/snap["file"]
                if sha(filename) != snap["sha256"]:
                    raise RuntimeError(f"raw snapshot modified: {filename}")
                run_dir = obs_base/row["id"]/mode/f"{index:02d}"
                run_dir.mkdir(parents=True, exist_ok=True)
                meta_path = run_dir/"snapshot.json"
                if meta_path.exists():
                    continue
                metadata = {"program": row["path"], "mode": mode, "index": index,
                            "final_complete": cap["exit_code"] == 0 and index == len(cap["snapshots"]),
                            "raw_file": filename.relative_to(HERE).as_posix(),
                            "raw_sha256": snap["sha256"], "rows": []}
                raw = filename.read_bytes()
                try:
                    json.loads(raw)
                except (ValueError, UnicodeError) as exc:
                    metadata.update(parse_status={"status": "invalid_json", "detail": str(exc)})
                    write_json(meta_path, metadata)
                    continue
                status, output = measured([NATIVE], raw)
                metadata["parse_status"] = status
                (run_dir/"native-parsed.txt").write_text(output, encoding="utf-8")
                if status["status"] == "ok":
                    try:
                        roots, warnings, effect, by_class = readout(output)
                    except (ValueError, IndexError) as exc:
                        status.update(status="invalid_native_graph", detail=str(exc))
                        roots = []
                    else:
                        metadata["wrapper_without_body"] = warnings
                    for body in roots:
                        row_dir = run_dir/f"body-{body}"
                        row_dir.mkdir(exist_ok=True)
                        filename = row_dir/"result.json"
                        if filename.exists():
                            metadata["rows"].append(filename.relative_to(HERE).as_posix())
                            continue
                        ordered, candidates, info = inspect_body(body, effect, by_class)
                        result = {"program_id": row["id"], "body_root": body, "raw_sha256": snap["sha256"],
                                  **info}
                        if info["applicable"]:
                            graph, ids = make_graph(ordered, candidates, effect, body)
                            result.update(checked_measurement(row_dir, raw, graph, ids, body))
                        write_json(filename, result)
                        metadata["rows"].append(filename.relative_to(HERE).as_posix())
                write_json(meta_path, metadata)
                print(row["id"], mode, index, len(metadata["rows"]), status["status"], flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=("study", "decompose", "exact"))
    ap.add_argument("graph", nargs="?", type=Path)
    ap.add_argument("tree", nargs="?", type=Path)
    args = ap.parse_args()
    if args.action == "study":
        study()
    else:
        print(json.dumps(worker(args.action, args.graph, args.tree)))
