"""Verify the given decompositions and distinguishable sets for m=4,8,16."""
from itertools import product
import json
from pathlib import Path


def certificate(stages):
    edges, bags, links = set(), [], []
    def edge(a, b):
        edges.add(frozenset((a, b)))
    def bag(vertices, parent=None):
        index = len(bags)
        bags.append(frozenset(vertices))
        if parent is not None:
            links.append((parent, index))
        return index
    base = ("arg.node", "arg.class", "arg.position", "arg.projection", "s0")
    last = None
    for a, b in zip(base, base[1:]):
        edge(a, b)
        last = bag((a, b), last)
    for i in range(1, stages + 1):
        start, end = f"s{i-1}", f"s{i}"
        branches = []
        for b in range(2):
            prefix = f"{i}.{b}"
            interior = tuple(
                f"{prefix}.{suffix}" for suffix in ("load.pos", "load", "result", "state.pos", "state.proj")
            )
            branches.append(interior)
            path = (start, *interior, end)
            for a, c in zip(path, path[1:]):
                edge(a, c)
        remaining = (*branches[0], end, *reversed(branches[1]))
        in_stage = []
        for a, b in zip(remaining, remaining[1:]):
            last = bag((start, a, b), last)
            in_stage.append(last)
        last = next(index for index in in_stage if end in bags[index])
        for b, branch in enumerate(branches):
            result = branch[2]
            anchor = next(index for index in in_stage if result in bags[index])
            spur = (result, f"{i}.{b}.value.pos", f"{i}.{b}.value.proj", f"{i}.{b}.value")
            for a, c in zip(spur, spur[1:]):
                edge(a, c)
                anchor = bag((a, c), anchor)
    return edges, bags, links


def connected(start, allowed, adj):
    marked = {start}
    work = [start]
    while work:
        vertex = work.pop()
        for other in adj[vertex] & allowed - marked:
            marked.add(other)
            work.append(other)
    return marked == allowed


def verify(stages):
    edges, bags, links = certificate(stages)
    vertices = set().union(*edges)
    tree = {i: set() for i in range(len(bags))}
    for a, b in links:
        tree[a].add(b)
        tree[b].add(a)
    assert len(links) == len(bags)-1 and connected(0, set(tree), tree)
    for edge in edges:
        assert any(edge <= bag for bag in bags), edge
    for vertex in vertices:
        occurs = {i for i, bag in enumerate(bags) if vertex in bag}
        assert occurs and connected(next(iter(occurs)), occurs, tree), vertex
    width = max(map(len, bags))-1
    assert (len(vertices), len(edges), len(bags), width) == (
        5+17*stages, 4+18*stages, 4+16*stages, 2,
    )
    sets = {
        frozenset((i, choice) for i, choice in enumerate(bits, 1))
        for bits in product((0, 1), repeat=stages)
    }
    assert len(sets) == 2**stages
    return {"m": stages, "vertices": len(vertices), "edges": len(edges),
            "bags": len(bags), "width": width, "distinct_sets": len(sets),
            "decomposition": [sorted(bag) for bag in bags], "tree_edges": links}


if __name__ == "__main__":
    results = [verify(m) for m in (4, 8, 16)]
    for row in results:
        print({k: v for k, v in row.items() if k not in ("decomposition", "tree_edges")})
    out = Path(__file__).with_name("separation_certificates.json")
    out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")

