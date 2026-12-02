"""JSON interface to the frozen exact extraction engine and certificate checker."""
import argparse
from decimal import Decimal
import hashlib
import json
from pathlib import Path

from extract import Graph, class_simple, price_text, same_json, solve, validate_proof, validate_witness


def load(path):
    raw = path.read_bytes()
    return json.loads(raw.decode("utf-8-sig"), parse_int=lambda value: int(Decimal(value))), hashlib.sha256(raw).hexdigest()


def write(path, obj):
    data = json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
    if path is None:
        print(data, end="")
    else:
        path.write_text(data, encoding="utf-8")


def main():
    cli = argparse.ArgumentParser()
    commands = cli.add_subparsers(dest="command", required=True)
    run = commands.add_parser("solve", help="return optimal DAG or no solution")
    run.add_argument("input", type=Path)
    run.add_argument("--decomposition", type=Path, help="JSON bags and edges")
    run.add_argument("--out", type=Path)
    run.add_argument("--proof", action="store_true", help="include all DP tables")
    verify = commands.add_parser("verify", help="verify a result or certificate")
    verify.add_argument("input", type=Path)
    verify.add_argument("result", type=Path)
    for command in (run, verify):
        command.add_argument("--scope", choices=("global", "simple"), default="global",
                             help="global optimum on state-acyclic inputs, or optimum among class-simple walks")
    args = cli.parse_args()
    data, digest = load(args.input)
    graph = Graph.from_dict(data, scope=args.scope)
    if args.command == "solve":
        tree = None
        if args.decomposition is not None:
            dec, _ = load(args.decomposition)
            tree = dec["bags"], dec["edges"]
        cert, stats = solve(graph, tree, with_tables=args.proof)
        write(args.out, {"input_sha256": digest, "scope": args.scope, "status": "optimal" if cert else "infeasible",
                         "witness": cert, "statistics": stats})
    else:
        result, _ = load(args.result)
        if result.get("scope", result.get("proof", {}).get("scope", "global")) != args.scope:
            raise SystemExit("result scope differs from requested scope")
        if result.get("input_sha256", digest) != digest:
            raise SystemExit("input digest mismatch")
        if "statistics" in result and "proof" in result["statistics"]:
            proof = result["statistics"]["proof"]
            if result["status"] != proof["kind"] or not same_json(result["witness"], proof["witness"]):
                raise SystemExit("result and proof disagree")
            validate_proof(graph, proof)
            print("Verified full certificate", args.scope, proof["kind"])
        elif "proof" in result:
            validate_proof(graph, result["proof"])
            print("Verified full certificate", args.scope, result["proof"]["kind"])
        else:
            cert = result.get("witness", result)
            if cert is None:
                raise SystemExit("infeasibility checking requires a full certificate")
            cost = validate_witness(graph, cert)
            if args.scope == "simple" and not class_simple(graph, cert):
                raise SystemExit("witness revisits an effectful class")
            print("Verified feasible DAG and reported cost", price_text(cost))


if __name__ == "__main__":
    main()

