"""Exact effect-safe extraction on a supplied incidence graph decomposition."""
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction
from graphlib import CycleError, TopologicalSorter
from decimal import Decimal
from math import lcm


def price_text(value):
    value = Fraction(value)
    numerator = str(Decimal(value.numerator))
    if value.denominator == 1:
        return numerator
    return numerator + "/" + str(Decimal(value.denominator))


def read_price(raw):
    if isinstance(raw, str) and len(raw) > 640:
        fields = raw.split("/")
        if 1 <= len(fields) <= 2 and all(f.lstrip("+-").isascii() and f.lstrip("+-").isdigit() for f in fields):
            return Fraction(*(int(Decimal(f)) for f in fields))
    return Fraction(raw)


def same_json(left, right):
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(same_json(val, right[k]) for k, val in left.items())
    if isinstance(left, list):
        return len(left) == len(right) and all(same_json(x, y) for x, y in zip(left, right))
    return left == right


def describe_steps(steps):
    return [{"bag": sorted(s.bag), "kind": s.kind, "children": list(s.children),
             "item": list(s.item) if isinstance(s.item, tuple) else s.item} for s in steps]


@dataclass(frozen=True)
class Node:
    owner: int
    symbol: str
    args: tuple[int, ...]
    weight: Fraction = Fraction(1)


class Graph:
    def __init__(self, effectful, nodes, root, *, scope="global"):
        if scope not in ("global", "simple"):
            raise ValueError("unknown optimization scope")
        self.scope = scope
        self.effectful = tuple(effectful)
        self.nodes = tuple(nodes)
        self.root = root
        self.class_count = count = len(self.effectful)
        if not all(type(b) is bool for b in self.effectful):
            raise ValueError("effectful must consist of booleans")
        if type(root) is not int or not 0 <= root < count or not self.effectful[root]:
            raise ValueError("root must be an effectful class")
        self.state = []
        self.arg = []
        self.members = [[] for _ in range(count)]
        self.edge_rules = {}
        self.incidence = [set() for _ in range(count + len(self.nodes))]
        self.forced = {root: 1}
        signatures = set()
        state_dependencies = TopologicalSorter()

        def link(src, dest, role, cls=None, state=False):
            self.incidence[src].add(dest)
            self.incidence[dest].add(src)
            self.edge_rules[tuple(sorted((src, dest)))] = (src, dest, role, cls, state)

        for i, node in enumerate(self.nodes):
            if any(type(c) is not int or not 0 <= c < count for c in (node.owner, *node.args)):
                raise ValueError("unknown e-class")
            if not isinstance(node.symbol, str) or not node.symbol or node.weight < 0:
                raise ValueError("invalid operator or weight")
            signature = (node.symbol, node.args)
            if signature in signatures:
                raise ValueError("congruence/hash-cons requires unique e-nodes")
            signatures.add(signature)
            self.members[node.owner].append(i)
            effect_args = [j for j, c in enumerate(node.args) if self.effectful[c]]
            if self.effectful[node.owner] and len(effect_args) > 1:
                raise ValueError("multiple effectful operands")
            is_arg = node.symbol == "Arg"
            if is_arg and (not self.effectful[node.owner] or node.args):
                raise ValueError("Arg must be an effectful leaf")
            self.arg.append(is_arg)
            state = None
            owner_vertex = count + i
            if self.effectful[node.owner]:
                if effect_args:
                    state = effect_args[0]
                    state_dependencies.add(node.owner, node.args[state])
                elif not is_arg:
                    self.forced[owner_vertex] = 0
            self.state.append(state)
            link(owner_vertex, node.owner, "member", node.owner)
            for index, child in enumerate(node.args):
                port = len(self.incidence)
                self.incidence.append(set())
                link(port, owner_vertex, "parent")
                link(child, port, "use", child, state == index)
        if any(not members for members in self.members):
            raise ValueError("empty e-class")
        try:
            tuple(state_dependencies.static_order())
        except CycleError as error:
            if scope == "global":
                raise ValueError("unrestricted optimality requires a state-acyclic input") from error
        self.denominator = lcm(*(n.weight.denominator for n in self.nodes))
        self.costs = tuple(int(n.weight * self.denominator) for n in self.nodes)

    @classmethod
    def from_dict(cls, data, *, scope="global"):
        return cls(data["effectful"], (
            Node(n["owner"], n["symbol"], tuple(n["args"]), read_price(n["weight"]))
            for n in data["nodes"]
        ), data["root"], scope=scope)

    def to_dict(self):
        return {"effectful": self.effectful, "root": self.root,
                "nodes": [{"owner": n.owner, "symbol": n.symbol, "args": n.args,
                           "weight": price_text(n.weight)} for n in self.nodes]}


@dataclass(frozen=True)
class Step:
    bag: frozenset[int]
    kind: str
    children: tuple[int, ...] = ()
    item: int | tuple[int, int] | None = None


def valid_tree(graph, bags, edges):
    if not bags or any(not bag <= set(range(len(graph.incidence))) for bag in bags):
        raise ValueError("bad decomposition vertex")
    tree = [set() for _ in bags]
    if len(edges) != len(bags) - 1:
        raise ValueError("decomposition must be a tree")
    for a, b in edges:
        if not 0 <= a < len(bags) or not 0 <= b < len(bags) or a == b or b in tree[a]:
            raise ValueError("bad decomposition edge")
        tree[a].add(b)
        tree[b].add(a)
    parent = {0: -1}
    traversal = [0]
    for a in traversal:
        for b in sorted(tree[a]):
            if b not in parent:
                parent[b] = a
                traversal.append(b)
    if len(traversal) != len(bags):
        raise ValueError("disconnected decomposition")
    positions = defaultdict(set)
    for i, bag in enumerate(bags):
        for vertex in bag:
            positions[vertex].add(i)
    for vertex in range(len(graph.incidence)):
        locations = positions[vertex]
        if not locations or sum(parent[i] not in locations for i in locations) != 1:
            raise ValueError(f"bad occurrence subtree for {vertex}")
    covered = {}
    for edge in graph.edge_rules:
        both = positions[edge[0]] & positions[edge[1]]
        if not both:
            raise ValueError(f"uncovered edge {edge}")
        covered[edge] = min(both)
    return tree, parent, traversal, covered


def min_fill_decomposition(graph):
    """Optional convenience heuristic. The claimed guarantee uses a supplied decomposition."""
    import networkx as nx
    from networkx.algorithms.approximation import treewidth_min_fill_in

    h = nx.Graph()
    h.add_nodes_from(range(len(graph.incidence)))
    h.add_edges_from(sorted(graph.edge_rules))
    _, tree = treewidth_min_fill_in(h)
    bags = sorted(tree, key=lambda b: tuple(sorted(b)))
    ids = {bag: i for i, bag in enumerate(bags)}
    return (bags, sorted(tuple(sorted((ids[a], ids[b]))) for a, b in tree.edges))


def normalize(graph, bags, edges):
    bags = tuple(frozenset(b) for b in bags)
    tree, parent, traversal, covered = valid_tree(graph, bags, edges)
    edge_site = defaultdict(list)
    for edge, site in covered.items():
        edge_site[site].append(edge)
    steps, subroot = [], {}

    def add(step):
        steps.append(step)
        return len(steps) - 1

    def adjust(child, requested):
        current = steps[child].bag
        for vertex in sorted(current - requested):
            current = current - {vertex}
            child = add(Step(current, "forget", (child,), vertex))
        for vertex in sorted(requested - current):
            current = current | {vertex}
            child = add(Step(current, "intro", (child,), vertex))
        return child

    for old in reversed(traversal):
        bag = bags[old]
        children = [adjust(subroot[c], bag) for c in sorted(tree[old]) if parent[c] == old]
        if children:
            current, *siblings = children
            for sibling in siblings:
                current = add(Step(bag, "join", (current, sibling)))
        else:
            current = adjust(add(Step(frozenset(), "leaf")), bag)
        for edge in sorted(edge_site[old]):
            current = add(Step(bag, "edge", (current,), edge))
        subroot[old] = current
    root = adjust(subroot[0], frozenset())
    assert root == len(steps) - 1
    return steps


EMPTY = ((), ())
MEMBER, USED, STATE = 1, 2, 4


def table_rows(graph, steps, tables, idx):
    step = steps[idx]
    if step.kind == "leaf":
        yield EMPTY, 0, ()
        return
    bag_classes = sorted(v for v in step.bag if v < graph.class_count)
    child, *siblings = step.children
    if step.kind == "join":
        [right] = siblings
        by_order = defaultdict(list)
        for key, (value, _) in tables[right].items():
            by_order[key[0]].append((key, value))
        for key, (value, _) in tables[child].items():
            sequence, counts = key
            for right_key, right_value in by_order[sequence]:
                other = right_key[1]
                if any(a & b & (MEMBER | STATE) for a, b in zip(counts, other)):
                    continue
                yield (sequence, tuple(a | b for a, b in zip(counts, other))), value + right_value, (key, right_key)
        return

    v = step.item
    if step.kind == "edge":
        src, dest, role, cls, consumes = graph.edge_rules[v]
        counter = bag_classes.index(cls) if cls is not None else None
    else:
        counter = None
        if v < graph.class_count:
            counter = (bag_classes if step.kind == "intro" else
                       sorted(c for c in steps[child].bag if c < graph.class_count)).index(v)

    for key, (value, _) in tables[child].items():
        seq, counts = key
        if step.kind == "intro":
            if counter is not None:
                counts = counts[:counter] + (0,) + counts[counter:]
            forced = graph.forced.get(v)
            if forced != 1:
                yield (seq, counts), value, (key,)
            if forced != 0:
                for j in range(len(seq) + 1):
                    yield (seq[:j] + (v,) + seq[j:], counts), value, (key,)
        elif step.kind == "forget":
            if counter is not None:
                mask = counts[counter]
                if v in seq:
                    if not mask & MEMBER or (v != graph.root and not mask & USED):
                        continue
                    if graph.effectful[v] and bool(mask & STATE) != (v != graph.root):
                        continue
                elif mask:
                    continue
                counts = counts[:counter] + counts[counter+1:]
            charge = 0
            if v in seq:
                seq = tuple(x for x in seq if x != v)
                enode = v - graph.class_count
                if 0 <= enode < len(graph.nodes):
                    charge = graph.costs[enode]
            yield (seq, counts), value + charge, (key,)
        else:
            src_on, dest_on = src in seq, dest in seq
            if role == "member":
                active = src_on
                if active and (not dest_on or counts[counter] & MEMBER):
                    continue
                updates = MEMBER
            elif role == "use":
                active = dest_on
                if active and (not src_on or (consumes and counts[counter] & STATE)):
                    continue
                updates = USED | (STATE if consumes else 0)
            else:
                if src_on != dest_on:
                    continue
                active = src_on
                updates = 0
            if active:
                if seq.index(src) >= seq.index(dest):
                    continue
                if counter is not None:
                    counts = counts[:counter] + (counts[counter] | updates,) + counts[counter+1:]
            yield (seq, counts), value, (key,)


def _compute_tables(graph, steps, supplied=None):
    tables = []
    for idx, _ in enumerate(steps):
        table = {}
        for key, value, refs in table_rows(graph, steps, tables, idx):
            former = table.get(key)
            if former is None or value < former[0]:
                table[key] = value, refs
        if supplied is not None:
            recorded = supplied[idx]
            if len(recorded) != len(table) or any(recorded.get(k) != v for k, (v, _) in table.items()):
                raise ValueError(f"table {idx} is incomplete or has wrong values")
        tables.append(table)
    return tables


def reconstruct(graph, steps, tables):
    chosen = {}
    pending = [(len(steps)-1, EMPTY)]
    while pending:
        idx, key = pending.pop()
        step = steps[idx]
        _, refs = tables[idx][key]
        pending.extend(zip(step.children, refs))
        if step.kind == "forget":
            v = step.item
            i = v - graph.class_count
            if 0 <= i < len(graph.nodes) and v in refs[0][0]:
                owner = graph.nodes[i].owner
                if owner in chosen:
                    raise RuntimeError("two representatives in backtrack")
                chosen[owner] = i

    output, place = [], {}
    for c in TopologicalSorter({c: graph.nodes[i].args for c, i in chosen.items()}).static_order():
        place[c] = len(output)
        output.append({"enode": chosen[c], "children": [place[a] for a in graph.nodes[chosen[c]].args]})
    root = place[graph.root]
    walk = actual_walk(graph, output, root)
    return {"version": 1, "kind": "feasible", "nodes": output, "root": root,
            "statewalk": walk, "cost": price_text(Fraction(tables[-1][EMPTY][0], graph.denominator))}


def actual_walk(graph, nodes, root):
    reverse = []
    cur = root
    while True:
        record = nodes[cur]
        i = record["enode"]
        reverse.append(cur)
        if graph.arg[i]:
            return list(reversed(reverse))
        state = graph.state[i]
        if state is None:
            raise ValueError("state chain does not end at Arg")
        cur = record["children"][state]


def validate_witness(graph, cert):
    if cert["version"] != 1 or cert["kind"] != "feasible":
        raise ValueError("invalid feasible certificate header")
    nodes, root = cert["nodes"], cert["root"]
    if type(root) is not int or not 0 <= root < len(nodes):
        raise ValueError("invalid root")
    seen, effects = set(), set()
    total = Fraction(0)
    for pos, record in enumerate(nodes):
        index, args = record["enode"], record["children"]
        if type(index) is not int or not 0 <= index < len(graph.nodes):
            raise ValueError("invalid e-node")
        node = graph.nodes[index]
        if len(args) != len(node.args) or any(type(c) is not int or not 0 <= c < pos for c in args):
            raise ValueError("invalid or non-topological reference")
        if tuple(graph.nodes[nodes[c]["enode"]].owner for c in args) != node.args:
            raise ValueError("argument class mismatch")
        signature = node.symbol, tuple(args)
        if signature in seen:
            raise ValueError("DAG duplicate")
        seen.add(signature)
        if graph.effectful[node.owner]:
            effects.add(pos)
        total += node.weight
    if graph.nodes[nodes[root]["enode"]].owner != graph.root:
        raise ValueError("wrong root class")
    reached, pending = set(), [root]
    while pending:
        pos = pending.pop()
        if pos not in reached:
            reached.add(pos)
            pending.extend(nodes[pos]["children"])
    if len(reached) != len(nodes):
        raise ValueError("unreachable witness nodes")
    walk = actual_walk(graph, nodes, root)
    reported = cert["statewalk"]
    if type(reported) is not list or any(type(index) is not int for index in reported):
        raise ValueError("statewalk IDs must be integers")
    if walk != reported or set(walk) != effects:
        raise ValueError("foreign or missing effect")
    ranks = {v: i for i, v in enumerate(walk)}
    peak = []
    for i, record in enumerate(nodes):
        earlier = max((peak[j] for j in record["children"]), default=-1)
        if i in ranks and earlier >= ranks[i]:
            raise ValueError("effect dependency does not point to a strict prefix")
        peak.append(ranks[i] if i in ranks else earlier)
    if price_text(total) != cert["cost"]:
        raise ValueError("reported price disagrees with DAG")
    return total


def class_simple(graph, cert):
    classes = [graph.nodes[cert["nodes"][i]["enode"]].owner for i in cert["statewalk"]]
    return len(classes) == len(set(classes))


def solve(graph, decomposition=None, *, with_tables=False):
    bags, edges = min_fill_decomposition(graph) if decomposition is None else decomposition
    steps = normalize(graph, bags, edges)
    tables = _compute_tables(graph, steps)
    witness = None
    if EMPTY in tables[-1]:
        witness = reconstruct(graph, steps, tables)
        validate_witness(graph, witness)
    report = {"width": max(len(step.bag) for step in steps)-1,
              "step_count": len(steps), "peak_states": max(map(len, tables))}
    if with_tables:
        report["proof"] = {
            "version": 1, "scope": graph.scope, "kind": "optimal" if witness else "infeasible",
            "decomposition": {"bags": [sorted(b) for b in bags], "edges": edges},
            "nice_decomposition": describe_steps(steps),
            "tables": [[(order, counts, price_text(Fraction(cost, graph.denominator)))
                        for (order, counts), (cost, _) in table.items()]
                       for table in tables],
            "witness": witness,
        }
    return witness, report


def validate_proof(graph, proof):
    if proof["version"] != 1 or proof["kind"] not in {"optimal", "infeasible"}:
        raise ValueError("wrong proof header")
    raw = proof["decomposition"]
    steps = normalize(graph, raw["bags"], raw["edges"])
    if proof.get("scope", "global") != graph.scope:
        raise ValueError("certificate scope disagrees with requested optimization")
    if not same_json(describe_steps(steps), proof["nice_decomposition"]):
        raise ValueError("nonmatching nice decomposition")
    if len(steps) != len(proof["tables"]):
        raise ValueError("wrong number of tables")
    cost_tables = []
    for rows in proof["tables"]:
        cost_table = {}
        for order, counts, price in rows:
            key = (tuple(order), tuple(counts))
            value = read_price(price) * graph.denominator
            if key in cost_table or value.denominator != 1 or value < 0:
                raise ValueError("duplicate or invalid table entry")
            cost_table[key] = int(value)
        cost_tables.append(cost_table)
    _compute_tables(graph, steps, supplied=cost_tables)
    if proof["kind"] == "infeasible":
        if EMPTY in cost_tables[-1] or proof["witness"] is not None:
            raise ValueError("claimed infeasibility is false")
    else:
        price = validate_witness(graph, proof["witness"])
        if not class_simple(graph, proof["witness"]):
            raise ValueError("witness revisits an effectful class")
        if EMPTY not in cost_tables[-1] or Fraction(cost_tables[-1][EMPTY], graph.denominator) != price:
            raise ValueError("witness does not match certified optimum")
