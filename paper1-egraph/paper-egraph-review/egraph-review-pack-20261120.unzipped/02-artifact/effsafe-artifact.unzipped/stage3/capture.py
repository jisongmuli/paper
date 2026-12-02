"""Select and capture the previously registered native eggcc corpus."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
COMMIT = "110794bf5509a02ad461233182d8f40fcc565fd3"
DIRECTORIES = ("tests/passing/brils/mem", "tests/passing/small")
EXCLUDED = {DIRECTORIES[0]+"/alloc.bril", DIRECTORIES[1]+"/mem_simple_store_forwarding.bril"}
MODES = ("roundtrip", "default")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def frozen_plan():
    expected, filename = (ROOT/"PREREG-EMP.sha256").read_text(encoding="utf-8").split()
    if filename != "PREREG-EMP.md" or sha(ROOT/filename) != expected:
        raise RuntimeError("invalid preregistration hash")
    return expected


def write_json(path, data):
    tmp = path.with_name(path.name+".part")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False)+"\n",
                   encoding="utf-8")
    tmp.replace(path)


def run(args, **options):
    return subprocess.run(["docker", *args], **options)


def selection(source):
    selected, rest = [], []
    for directory in DIRECTORIES:
        pool = sorted(
            (p.relative_to(source).as_posix() for p in (source/directory).rglob("*.bril")
             if p.is_file() and not p.is_symlink() and p.relative_to(source).as_posix() not in EXCLUDED),
            key=lambda p: p.encode("utf-8"))
        selected.extend(pool[:12])
        rest.extend(pool[12:])
    selected.extend(sorted(rest, key=lambda p: p.encode("utf-8"))[:24-len(selected)])
    if len(selected) != 24 or len(set(selected)) != 24:
        raise RuntimeError("predeclared source pools do not yield 24 distinct programs")
    return sorted(selected, key=lambda p: p.encode("utf-8"))


def collect(source, container):
    digest = frozen_plan()
    if source.name != "eggcc-"+COMMIT:
        raise RuntimeError("source path must identify the pinned release")
    rows = [{"id": f"p{i:02d}", "path": rel, "sha256": sha(source/rel)}
            for i, rel in enumerate(selection(source), 1)]
    manifest = {"prereg_sha256": digest, "commit": COMMIT, "programs": rows}
    path = HERE/"corpus.json"
    if path.exists() and json.loads(path.read_text(encoding="utf-8")) != manifest:
        raise RuntimeError("corpus differs from the already selected manifest")
    (HERE/"raw").mkdir(exist_ok=True)
    write_json(path, manifest)
    for row in rows:
        for mode in MODES:
            mark = f'{row["id"]}/{mode}'
            folder = HERE/"raw"/mark
            folder.mkdir(parents=True, exist_ok=True)
            source_copy = folder.parent/"source.bril"
            if not source_copy.exists():
                source_copy.write_bytes((source/row["path"]).read_bytes())
            status = folder/"capture.json"
            if status.exists():
                continue
            if any(folder.iterdir()):
                i = 1
                while (archive := folder.with_name(f"{mode}-interrupted-{i:02d}")).exists():
                    i += 1
                folder.rename(archive)
                folder.mkdir()
            out = f"/project/stage3/raw/{mark}"
            binary = "/build/eggcc/target/debug/eggcc"
            args = [binary, "--egraph-out-dir", out]
            env = []
            if mode == "roundtrip":
                args = ["/tmp/stage3-roundtrip/eggcc", "--run-mode", "check-extract-identical"]
                env = ["-e", f"EGGCC_CAPTURE_DIR={out}"]
            time_flag = ["timeout", "--kill-after=2s", "120s"]
            with (folder/"stdout.txt").open("wb") as stdout, (folder/"stderr.txt").open("wb") as stderr:
                result = run(["exec", *env, container, *time_flag, *args, "/source/"+row["path"]],
                             stdout=stdout, stderr=stderr)
            snapshots = []
            for candidate in sorted(folder.glob("*.json")):
                snapshots.append({"file": candidate.name, "sha256": sha(candidate)})
            write_json(status, {"exit_code": result.returncode,
                                "timed_out": result.returncode in (124, 137),
                                "snapshots": snapshots,
                                "incomplete_files": sorted(x.name for x in folder.glob("*.part"))})
            print(mark, result.returncode, len(snapshots), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("--container", default="codex-egraph-stage3-study")
    args = parser.parse_args()
    collect(args.source, args.container)
