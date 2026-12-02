"""Seeded validation against the probe's concrete-term oracle and a separate ILP."""
from collections import Counter
from dataclasses import replace
from fractions import Fraction
from pathlib import Path
import json
import math
from random import Random
import sys
from time import perf_counter

from extract import Graph, Node, solve, validate_proof

HOME = Path(__file__).resolve().parent
sys.path.insert(0, str(HOME.parent/"probe"))
from compare_small import Fixture, Node as ProbeNode
from compare_small import exhaustive, fixtures, independently_encoded

SEED = 20261120
FAMILIES = ("yes", "no", "pure-loop", "early-late")


def model(fixture):
    ids = {label: i for i, label in enumerate(dict.fromkeys(n.cls for n in fixture.nodes))}
    return Graph([c in fixture.effect for c in ids], [
        Node(ids[n.cls], n.name, tuple(ids[c] for c in n.children), Fraction(n.cost))
        for n in fixture.nodes
    ], ids[fixture.root])


def random_fixture(random, name, i):
    cases = list(fixtures())
    by_family = [row for row in cases if row.name.startswith(name + "-")]
    base = by_family[random.randrange(len(by_family))]
    nodes = list(base.nodes)
    actual = random.randrange(4)
    # Some instances add a follow-up consumer, extra identity choices, or an
    # alternate state term with the same declared semantics as its sibling.
    effect = set(base.effect)
    root = base.root
    if name != "no" and actual & 1:
        pure_inputs = [c for c in ("VALUE", "COPY") if any(p.cls == c for p in nodes)]
        n_args = random.randrange(1, 4)
        args = tuple(random.choice(pure_inputs) for _ in range(n_args)) + (root,)
        nodes.append(ProbeNode("follow_up", "ROOT2", args, len(args)-1))
        root = "ROOT2"
        effect.add(root)
    if name in {"pure-loop", "early-late"} and actual & 2:
        nodes.append(ProbeNode("alias_LOOP", "VALUE", ("VALUE",), transparent_loop=True))
    if name in {"yes", "no"} and actual & 2:
        main = next(row for row in nodes if row.cls == "R")
        nodes.append(replace(main, name="variant_" + main.name))
    nodes = [replace(n, cost=random.randrange(9)) for n in nodes]
    random.shuffle(nodes)
    suffix = str(i+1).zfill(3)
    return Fixture(name + "-" + suffix, frozenset(effect), root, tuple(nodes))


def separation(m):
    # Flatt-compatible read-only alternatives from the probe, with distinct
    # pure projections. All reads leave their input state unchanged.
    effects, nodes = [], []

    def cls(is_effectful):
        effects.append(is_effectful)
        return len(effects)-1

    arg, start = cls(True), cls(True)
    nodes.extend([Node(arg, "Arg", (), Fraction(0)),
                  Node(start, "arg-state", (arg,), Fraction(0))])
    for stage in range(m):
        end = cls(True)
        for bit in (0, 1):
            result, pure = cls(True), cls(False)
            nodes.extend([
                Node(result, f"read{stage}/{bit}", (start,), Fraction(1+bit)),
                Node(end, "state-projection", (result,), Fraction(0)),
                Node(pure, "pure-projection", (result,), Fraction(0)),
            ])
        start = end
    return Graph(effects, nodes, start)


def medium_graph(length, family, seed):
    random = Random(seed)
    if family == "separation":
        return separation(length)
    effects = [True]
    nodes = [Node(0, "Arg", (), Fraction(0))]

    def new(effect):
        effects.append(effect)
        return len(effects)-1

    tail = 0
    for k in range(length):
        p, q, shared, sink = new(False), new(False), new(False), new(True)
        base = random.randrange(2, 7)
        nodes.extend([
            Node(shared, f"shared{k}", (), Fraction(base)),
            Node(p, f"const_p{k}", (), Fraction(base-1)),
            Node(q, f"const_q{k}", (), Fraction(base-1)),
            Node(p, "value-projection-p", (shared,), Fraction(0)),
            Node(q, "value-projection-q", (shared,), Fraction(0)),
            Node(sink, "consume", (p, q, tail), Fraction(random.randrange(1, 7))),
        ])
        if family == "pure-loop":
            nodes.extend([Node(p, "identity-p", (p,), Fraction(1)),
                          Node(q, "identity-q", (q,), Fraction(0))])
        if family == "mixed":
            nodes.extend([Node(q, "identity-q", (q,), Fraction(0)),
                          Node(sink, "consume_alt", (p, q, tail), Fraction(8))])
        tail = sink
    return Graph(effects, nodes, tail)


def ilp(graph):
    """Independent class-level mixed-integer constraints solved by HiGHS."""
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, milp
    from scipy.sparse import coo_matrix

    nodes, n, c = graph.nodes, len(graph.nodes), graph.class_count
    width = n + 2*c
    terms, lower, upper = [], [], []

    def add(coefficients, lo=-math.inf, hi=math.inf):
        terms.append(coefficients)
        lower.append(lo)
        upper.append(hi)

    add({n+graph.root: 1}, 1, 1)
    for owner in range(c):
        owners = {i: 1 for i in graph.members[owner]}
        add({**owners, n+owner: -1}, 0, 0)
        uses = {i: 1 for i, node in enumerate(nodes) if owner in node.args}
        if owner != graph.root:
            add({**uses, n+owner: -1}, 0)
        if graph.effectful[owner]:
            consumed = {i: 1 for i, off in enumerate(graph.state)
                        if off is not None and nodes[i].args[off] == owner}
            if owner != graph.root:
                consumed[n+owner] = -1
            add(consumed, 0, 0)
    for i, node in enumerate(nodes):
        if graph.forced.get(c+i) == 0:
            add({i: 1}, 0, 0)
        for child in set(node.args):
            add({i: 1, n+child: -1}, hi=0)
            ranks = {n+c+child: 1, n+c+node.owner: -1} if child != node.owner else {}
            add({**ranks, i: c}, hi=c-1)
    ra, ca, coefficients = [], [], []
    for row, entries in enumerate(terms):
        for k, value in entries.items():
            ra.append(row)
            ca.append(k)
            coefficients.append(value)
    constraints = coo_matrix((coefficients, (ra, ca)), shape=(len(terms), width)).tocsc()
    cost = np.array([*graph.costs, *([0]*(2*c))], dtype=float)
    result = milp(cost, integrality=np.ones(width),
                  bounds=Bounds(np.zeros(width), np.array([1]*(n+c)+[c-1]*c)),
                  constraints=LinearConstraint(constraints, lower, upper),
                  options={"mip_rel_gap": 0.0, "time_limit": 180.0})
    if result.status == 2:
        return None
    if result.status != 0:
        raise RuntimeError(f"ILP status {result.status}: {result.message}")
    solution = tuple(round(float(x)) for x in result.x)
    if any(abs(float(raw)-k) > 1e-5 for raw, k in zip(result.x, solution)):
        raise RuntimeError("ILP supplied non-integral values")
    for row, lo, hi in zip(terms, lower, upper):
        value = sum(a*solution[j] for j, a in row.items())
        if not lo <= value <= hi:
            raise RuntimeError("integer recheck found a violated constraint")
    objective = sum(weight*chosen for weight, chosen in zip(graph.costs, solution))
    if abs(float(result.mip_dual_bound)-objective) > 1e-4:
        raise RuntimeError("ILP integer objective and dual bound differ")
    return Fraction(objective, graph.denominator)


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def fail(case, graph, expected, got):
    write_json(HOME/"FIRST-DISCREPANCY.json", {"id": case, "graph": graph.to_dict(),
                                              "expected": expected, "got": got})
    raise SystemExit(f"STOP on {case}: expected {expected}, got {got}")


def validate_small():
    random = Random(SEED)
    baseline = list(fixtures())
    cases = [random_fixture(random, family, i) for family in FAMILIES for i in range(128)]
    rows = []
    with (HOME/"small-checkpoint.jsonl").open("w", encoding="utf-8") as out:
        for sample, corpus in [(f, "probe") for f in baseline] + [(f, "random") for f in cases]:
            graph = model(sample)
            start = perf_counter()
            witness, stats = solve(graph)
            seconds = perf_counter()-start
            cost = None if witness is None else Fraction(witness["cost"])
            oracle, raw_count, split_use = exhaustive(sample)
            expected = independently_encoded(sample)
            if cost != oracle or cost != expected:
                fail(sample.name, graph, [str(oracle), str(expected)], str(cost))
            row = {"case": sample.name, "corpus": corpus, "enodes": len(graph.nodes),
                   "cost": None if cost is None else str(cost), "raw_terms": raw_count,
                   "split_terms": split_use, "seconds": seconds, **stats}
            rows.append(row)
            out.write(json.dumps(row)+"\n")
            out.flush()
    for original in (baseline[0], baseline[8]):
        graph = model(original)
        witness, stats = solve(graph, with_tables=True)
        validate_proof(graph, stats["proof"])
        path = HOME/f"{original.name}-proof.json"
        write_json(path, {"graph": graph.to_dict(), "proof": stats["proof"]})
        broken = stats["proof"]
        broken["tables"][0] = []
        try:
            validate_proof(graph, broken)
        except ValueError:
            pass
        else:
            fail(original.name+"-certificate", graph, "reject missing leaf", "accepted")
    write_json(HOME/"small-results.json", rows)
    print("small optimum agreement", len(rows), Counter(row["corpus"] for row in rows))


def validate_medium():
    rows = []
    with (HOME/"medium-checkpoint.jsonl").open("w", encoding="utf-8") as output:
        for family in ("separation", "pure-loop", "mixed"):
            for length in (16, 20, 24, 32):
                label = family+"-"+str(length)
                graph = medium_graph(length, family, SEED+length)
                t0 = perf_counter()
                witness, stats = solve(graph)
                dp_seconds = perf_counter()-t0
                t0 = perf_counter()
                cost = ilp(graph)
                ilp_seconds = perf_counter()-t0
                actual = None if witness is None else Fraction(witness["cost"])
                if actual != cost:
                    fail(label, graph, str(cost), str(actual))
                record = {"case": label, "enodes": len(graph.nodes), "copied_value": str(actual),
                          "ilp_cost": str(cost), "dp_seconds": dp_seconds, "ilp_seconds": ilp_seconds,
                          **stats}
                rows.append(record)
                output.write(json.dumps(record)+"\n")
                output.flush()
    write_json(HOME/"medium-results.json", rows)
    print("ILP optimum agreement", len(rows), "medium instances")


if __name__ == "__main__":
    if (HOME/"FIRST-DISCREPANCY.json").exists():
        raise SystemExit("Stopped because the first discrepancy record exists.")
    {"small": validate_small, "medium": validate_medium}[sys.argv[1]]()

