"""JSON interface to the frozen exact extraction engine and certificate checker."""
import argparse
import hashlib
import json
from pathlib import Path

from extract import Graph, solve, validate_proof, validate_witness


def load(path):
    raw = path.read_bytes()
    return json.loads(raw.decode("utf-8-sig")), hashlib.sha256(raw).hexdigest()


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
    args = cli.parse_args()
    data, digest = load(args.input)
    graph = Graph.from_dict(data)
    if args.command == "solve":
        tree = None
        if args.decomposition is not None:
            dec, _ = load(args.decomposition)
            tree = dec["bags"], dec["edges"]
        cert, stats = solve(graph, tree, with_tables=args.proof)
        write(args.out, {"input_sha256": digest, "status": "optimal" if cert else "infeasible",
                         "witness": cert, "statistics": stats})
    else:
        result, _ = load(args.result)
        if result.get("input_sha256", digest) != digest:
            raise SystemExit("input digest mismatch")
        if "statistics" in result and "proof" in result["statistics"]:
            proof = result["statistics"]["proof"]
            if result["status"] != proof["kind"] or result["witness"] != proof["witness"]:
                raise SystemExit("result and proof disagree")
            validate_proof(graph, proof)
            print("Verified full certificate", proof["kind"])
        elif "proof" in result:
            validate_proof(graph, result["proof"])
            print("Verified full certificate", result["proof"]["kind"])
        else:
            cert = result.get("witness", result)
            if cert is None:
                raise SystemExit("infeasibility checking requires a full certificate")
            print("Verified feasible DAG and reported cost", validate_witness(graph, cert))


if __name__ == "__main__":
    main()

