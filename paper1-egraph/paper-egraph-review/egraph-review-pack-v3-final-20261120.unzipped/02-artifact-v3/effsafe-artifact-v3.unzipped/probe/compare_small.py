"""One-shot exhaustive/Z3 comparison for the 32 frozen probe cases."""
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from functools import cache
from itertools import product
import json
from pathlib import Path

import z3


@dataclass(frozen=True)
class Node:
    name: str
    cls: str
    children: tuple[str, ...] = ()
    state: int | None = None
    cost: int = 1
    transparent_loop: bool = False


@dataclass(frozen=True)
class Fixture:
    name: str
    effect: frozenset[str]
    root: str
    nodes: tuple[Node, ...]


def fixtures():
    base = (Node("Arg", "ARG", cost=0),
            Node("Arg.state", "START", ("ARG",), 0, 0))
    for i in range(8):
        copies = 1 + i % 3
        weight = i % 4
        nodes = base + (
            Node("read", "R", ("START",), 0, 1 + i % 2),
            Node("read.value", "VALUE", ("R",), cost=weight),
            Node("read.state", "NEXT", ("R",), 0, 0),
            Node("emit", "MID", ("VALUE", "NEXT"), 1, 2),
            Node("finish", "ROOT", ("VALUE",) * copies + ("MID",), copies, 1),
            Node("known_value", "VALUE", cost=4 - weight),
        )
        effect = frozenset(("ARG", "START", "R", "NEXT", "MID", "ROOT"))
        yield Fixture(f"yes-{i+1:02}", effect, "ROOT", nodes)
    for i in range(8):
        copies = 1 + i % 3
        nodes = base + (
            Node("read_on_chain", "R", ("START",), 0, i % 2),
            Node("side_read", "SIDE", ("START",), 0, 1),
            Node("side_read.value", "SIDE_VALUE", ("SIDE",), cost=i % 4),
            Node("read_on_chain.state", "NEXT", ("R",), 0, 0),
            Node("finish", "ROOT", ("SIDE_VALUE",) * copies + ("NEXT",), copies, 1),
        )
        effect = frozenset(("ARG", "START", "R", "SIDE", "NEXT", "ROOT"))
        yield Fixture(f"no-{i+1:02}", effect, "ROOT", nodes)
    for i in range(8):
        nodes = base + (
            Node("read", "R", ("START",), 0, 2),
            Node("read.value", "VALUE", ("R",), cost=1),
            Node("read.state", "NEXT", ("R",), 0, 0),
            Node("consume", "MID", ("VALUE", "NEXT"), 1, 1),
            Node("id_value", "VALUE", ("VALUE",), cost=i % 2, transparent_loop=True),
            Node("id_copy", "COPY", ("VALUE",), cost=1),
            Node("id_again", "COPY", ("COPY",), cost=1 + i % 3, transparent_loop=True),
            Node("finish", "ROOT", ("VALUE",) * (1+i%3) + ("COPY", "MID"), 2+i%3, 1),
        )
        effect = frozenset(("ARG", "START", "R", "NEXT", "MID", "ROOT"))
        yield Fixture(f"pure-loop-{i+1:02}", effect, "ROOT", nodes)
    for i in range(8):
        nodes = base + (
            Node("known", "VALUE", cost=1 + i % 5),
            Node("early", "EARLY", ("VALUE", "START"), 1, 1),
            Node("late_read_a", "LATE", ("EARLY",), 0, 2),
            Node("late_read_b", "LATE", ("EARLY",), 0, 1 + i % 3),
            Node("late_read.value", "VALUE", ("LATE",), cost=i % 2),
            Node("late_read.state", "NEXT", ("LATE",), 0, 0),
            Node("finish", "ROOT", ("VALUE", "VALUE", "NEXT"), 2, 1),
        )
        effect = frozenset(("ARG", "START", "EARLY", "LATE", "NEXT", "ROOT"))
        yield Fixture(f"early-late-{i+1:02}", effect, "ROOT", nodes)


def exhaustive(fixture):
    by_class = defaultdict(list)
    for node in fixture.nodes:
        if not node.transparent_loop:
            by_class[node.cls].append(node)

    @cache
    def subterms(term):
        _, children = term
        return frozenset((term,)).union(*(subterms(c) for c in children))

    def effects(term):
        return {part for part in subterms(term) if part[0].cls in fixture.effect}

    def raw_statewalk(term):
        if term[0].name == "Arg":
            return (term,)
        index = term[0].state
        return raw_statewalk(term[1][index]) + (term,)

    def safe(term):
        walk = raw_statewalk(term)
        if effects(term) != set(walk):
            return False
        return all(
            all(effects(child) <= set(walk[:i]) for child in item[1])
            for i, item in enumerate(walk)
        )

    @cache
    def operands(cls, walk):
        if cls in fixture.effect:
            return tuple(term for term in walk if term[0].cls == cls)
        return tuple(
            (node, combination)
            for node in by_class[cls]
            for combination in product(*(operands(c, walk) for c in node.children))
        )

    arg, = (node for node in fixture.nodes if node.name == "Arg")
    stack = [((arg, ()),)]
    safe_roots = set()
    while stack:
        walk = stack.pop()
        tail = walk[-1]
        if tail[0].cls == fixture.root:
            assert safe(tail)
            safe_roots.add(tail)
            continue
        for node in fixture.nodes:
            if node.state is None or node.children[node.state] != tail[0].cls:
                continue
            assert node.cls not in {item[0].cls for item in walk}
            child_terms = [
                (tail,) if index == node.state else operands(child, walk)
                for index, child in enumerate(node.children)
            ]
            for children in product(*child_terms):
                assert all(effects(child) <= set(walk) for child in children)
                stack.append(walk + ((node, children),))

    def cost(term):
        return sum(part[0].cost for part in subterms(term))

    split_representations = 0
    for term in safe_roots:
        classes = Counter(part[0].cls for part in subterms(term))
        split_representations += any(count > 1 for count in classes.values())
    return min(map(cost, safe_roots), default=None), len(safe_roots), split_representations


def independently_encoded(fixture):
    nodes = fixture.nodes
    classes = set(node.cls for node in nodes)
    used = {cls: z3.Bool("class." + cls) for cls in classes}
    ranks = {cls: z3.Int("rank." + cls) for cls in classes}
    pick = {node: z3.Bool("node." + node.name) for node in nodes}
    solver = z3.Optimize()
    solver.add(used[fixture.root])
    for cls in sorted(classes):
        members = [pick[node] for node in nodes if node.cls == cls]
        solver.add(z3.Sum([z3.If(member, 1, 0) for member in members]) == z3.If(used[cls], 1, 0))
        uses = [pick[node] for node in nodes if cls in node.children]
        if cls != fixture.root:
            solver.add(z3.Implies(used[cls], z3.Or(uses)))
        if cls in fixture.effect:
            consuming = [
                z3.If(pick[node], 1, 0) for node in nodes
                if node.state is not None and node.children[node.state] == cls
            ]
            total = z3.Sum(consuming) if consuming else z3.IntVal(0)
            solver.add(total == (0 if cls == fixture.root else z3.If(used[cls], 1, 0)))
    for node in nodes:
        for cls in node.children:
            solver.add(z3.Implies(pick[node], z3.And(used[cls], ranks[cls] < ranks[node.cls])))
    objective = z3.Sum([z3.If(pick[node], node.cost, 0) for node in nodes])
    solver.minimize(objective)
    result = solver.check()
    if result == z3.unsat:
        return None
    if result != z3.sat:
        raise RuntimeError(solver.reason_unknown())
    return solver.model().eval(objective).as_long()


def main():
    rows = []
    case_list = tuple(fixtures())
    assert len(case_list) == 32 and len(set(case.name for case in case_list)) == 32
    for fixture in case_list:
        assert len(fixture.nodes) <= 16
        assert all(
            node.cls in fixture.effect or node.state is None
            for node in fixture.nodes
        )
        assert all(
            node.state is not None or node.name == "Arg"
            for node in fixture.nodes if node.cls in fixture.effect
        )
        exact, candidates, split = exhaustive(fixture)
        smt = independently_encoded(fixture)
        assert exact == smt, (fixture.name, exact, smt)
        assert (exact is None) == fixture.name.startswith("no-")
        rows.append({
            "id": fixture.name, "enodes": len(fixture.nodes), "safe_root_terms": candidates,
            "multi_representative_terms": split, "exhaustive": exact, "z3": smt,
        })
    out = Path(__file__).resolve().parent
    cases = [{"id": f.name, "effect": sorted(f.effect), "root": f.root,
              "nodes": [asdict(node) for node in f.nodes]} for f in case_list]
    (out / "fixtures.json").write_text(json.dumps(cases, indent=2) + "\n", encoding="utf-8")
    (out / "comparison.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    print(f"{len(rows)}/32 agree, max e-nodes {max(row['enodes'] for row in rows)}, "
          f"safe term counts {sum(row['safe_root_terms'] for row in rows)}, "
          f"multi-representative terms {sum(row['multi_representative_terms'] for row in rows)}")
    print(f"Z3 {z3.get_version_string()}")


if __name__ == "__main__":
    main()

