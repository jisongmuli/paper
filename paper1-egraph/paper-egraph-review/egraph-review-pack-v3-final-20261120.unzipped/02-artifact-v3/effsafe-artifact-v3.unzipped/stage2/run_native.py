"""Synthetic algorithm comparison with the pinned native eggcc/Tiger library."""
from argparse import ArgumentParser
from fractions import Fraction
from pathlib import Path
from random import Random
from statistics import median
from time import perf_counter
import json
import os
import subprocess

from extract import Graph, Node, actual_walk, min_fill_decomposition, solve, validate_witness
from run_checks import SEED, fail, write_json

HERE = Path(__file__).resolve().parent
WEIGHTS = {"Arg": 0, "Const": 10, "Add": 100, "Neg": 100, "Get": 1,
           "Print": 500, "Load": 500, "Single": 0}


class Build:
    def __init__(self):
        self.effect, self.nodes, self.opcodes = [], [], []

    def cls(self, is_effectful):
        self.effect.append(is_effectful)
        return len(self.effect) - 1

    def node(self, owner, symbol, opcode, *args):
        self.nodes.append(Node(owner, symbol, args, Fraction(WEIGHTS[opcode])))
        self.opcodes.append(opcode)

    def finish(self, root):
        return Graph(self.effect, self.nodes, root), self.opcodes


def separation_corpus(m):
    b = Build()
    arg = b.cls(True)
    start = b.cls(True)
    b.node(arg, "Arg", "Arg")
    b.node(start, "initial-state", "Get", arg)
    for i in range(m):
        end = b.cls(True)
        for bit in (0, 1):
            read, probe = b.cls(True), b.cls(False)
            b.node(read, f"read[{i},{bit}]", "Load", start)
            b.node(end, "read.state", "Get", read)
            b.node(probe, "read.value", "Get", read)
        start = end
    return b.finish(start)


def quality_corpus(i):
    rng = Random(SEED * 3 + i)
    b = Build()
    tail = b.cls(True)
    b.node(tail, "Arg", "Arg")
    for k in range(1 + i % 8):
        const0, const1, shared, p, q = (b.cls(False) for _ in range(5))
        b.node(const0, f"fixed-left[{k}]", "Const")
        b.node(const1, f"fixed-right[{k}]", "Const")
        b.node(shared, "shared-pair", "Add", const0, const1)
        alternatives = [("get-left", "Get", p, shared),
                        ("get-right", "Get", q, shared),
                        ("standalone-left", "Neg", p, const0),
                        ("standalone-right", "Neg", q, const1)]
        if (i+k) % 4 == 0:
            alternatives[2] = ("literal-left", "Const", p, None)
        if (i+k) % 5 == 0:
            alternatives[3] = ("literal-right", "Const", q, None)
        rng.shuffle(alternatives)
        for name, opcode, owner, arg in alternatives:
            b.node(owner, f"{name}[{k}]", opcode, *(() if arg is None else (arg,)))
        sink = b.cls(True)
        args = (p, q, tail) if rng.randrange(2) else (q, p, tail)
        b.node(sink, "emit", "Print", *args)
        if i % 6 == 0:
            b.node(sink, "emit_alt", "Print", *args)
        tail = sink
    return b.finish(tail)


def native_data(graph, opcodes):
    lines = [str(graph.root), str(graph.class_count)]
    for c, members in enumerate(graph.members):
        lines.append(f"{int(graph.effectful[c])} {len(members)}")
        for i in members:
            node = graph.nodes[i]
            lines.append(f"probe_{i}###{opcodes[i]}")
            lines.append(" ".join(str(x) for x in (len(node.args), *node.args)))
    return "\n".join(lines)+"\n"


def run_tiger(container, graph, opcodes, liveness, satellite):
    binary = os.environ.get("EFFSAFE_TIGER_BIN")
    command = [binary] if binary else ["docker", "exec", "-i", container, "/build/tiger-stage2"]
    proc = subprocess.run(
        [*command, str(int(liveness)), str(int(satellite))],
        input=native_data(graph, opcodes), text=True, capture_output=True, timeout=180,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"native Tiger exited {proc.returncode}: {proc.stderr[-2000:]}")
    terms, mapped, old_to_new = [], {}, []
    seconds = None
    for line in proc.stdout.splitlines():
        fields = line.split()
        if fields[0] == "SECONDS":
            seconds = float(fields[1])
        elif fields[0] == "NODE":
            cls, local, *old_args = map(int, fields[1:])
            idx = graph.members[cls][local]
            args = tuple(old_to_new[x] for x in old_args)
            key = (idx, args)
            if key not in mapped:
                mapped[key] = len(terms)
                terms.append({"enode": idx, "children": list(args)})
            old_to_new.append(mapped[key])
    if seconds is None or not terms:
        raise RuntimeError("missing native extraction")
    root = old_to_new[-1]
    reachable, pending = set(), [root]
    while pending:
        j = pending.pop()
        if j not in reachable:
            reachable.add(j)
            pending.extend(terms[j]["children"])
    keep = sorted(reachable)
    renumber = {src: loc for loc, src in enumerate(keep)}
    trimmed = [{"enode": terms[i]["enode"], "children": [renumber[x] for x in terms[i]["children"]]}
               for i in keep]
    root = renumber[root]
    cost = sum((graph.nodes[n["enode"]].weight for n in trimmed), Fraction(0))
    cert = {"kind": "feasible", "version": 1, "nodes": trimmed, "root": root,
            "statewalk": actual_walk(graph, trimmed, root), "cost": str(cost)}
    validated = validate_witness(graph, cert)
    return seconds, validated


def quality(container):
    rows = []
    for i in range(48):
        graph, opcodes = quality_corpus(i)
        optimum, stats = solve(graph)
        expected = Fraction(optimum["cost"])
        seconds, actual = run_tiger(container, graph, opcodes, True, True)
        if actual < expected:
            fail("native-quality-"+str(i), graph, str(expected), str(actual))
        rows.append({"id": i, "enodes": len(graph.nodes), "width": stats["width"],
                     "optimum": str(expected), "native_cost": str(actual),
                     "gap": str(actual-expected), "percent_gap": float((actual-expected)*100/expected),
                     "native_seconds": seconds})
    write_json(HERE/"statewalk-quality.json", rows)
    print("native quality", len(rows), "cases",
          sum(Fraction(row["gap"]) > 0 for row in rows), "nonzero gaps")


def scaling(container):
    rows = []
    for m in (2, 4, 6, 8, 10, 12, 14, 16):
        graph, opcodes = separation_corpus(m)
        decomposition = min_fill_decomposition(graph)
        times = []
        for _ in range(3):
            t0 = perf_counter()
            answer, stats = solve(graph, decomposition)
            times.append(perf_counter()-t0)
        cost = Fraction(answer["cost"])
        baseline = {}
        for mode in (False, True):
            native = [run_tiger(container, graph, opcodes, mode, mode) for _ in range(3)]
            if any(price != cost for _, price in native):
                fail(f"native-separation-{m}", graph, str(cost), str(native))
            baseline["optimized" if mode else "unpruned"] = [seconds for seconds, _ in native]
        rows.append({"m": m, "enodes": len(graph.nodes), "incidence_vertices": len(graph.incidence),
                     "theoretical_statewalk_width": 2**m, "cost": str(cost), **stats,
                     "exact_times": times, "exact_median": median(times), "native_times": baseline,
                     "native_medians": {label: median(ts) for label, ts in baseline.items()}})
        write_json(HERE/"statewalk-scaling.json", rows)
        print("scale", m, stats["width"], {k: round(median(v), 6) for k, v in baseline.items()}, flush=True)

    graph, _ = separation_corpus(8)
    bags, edges = min_fill_decomposition(graph)
    wide = []
    anchors = sorted(range(graph.class_count), reverse=True)[:3]
    for i in range(4):
        inflated = [bag | set(anchors[:i]) for bag in bags]
        t0 = perf_counter()
        cert, stats = solve(graph, (inflated, edges))
        price = Fraction(cert["cost"])
        assert price == Fraction(rows[3]["cost"])
        wide.append({**stats, "anchors": anchors[:i], "seconds": perf_counter()-t0, "cost": str(price)})
    write_json(HERE/"bag-width-sensitivity.json", wide)


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("kind", choices=["quality", "scaling"])
    parser.add_argument("--container", default="codex-egraph-stage2-reference")
    args = parser.parse_args()
    if (HERE/"FIRST-DISCREPANCY.json").exists():
        raise SystemExit("Stopped because the first discrepancy record exists.")
    {"quality": quality, "scaling": scaling}[args.kind](args.container)

