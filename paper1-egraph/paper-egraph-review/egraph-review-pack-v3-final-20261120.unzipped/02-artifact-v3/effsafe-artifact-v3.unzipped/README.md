# V3 companion to Exact Effect-Safe E-Graph Extraction at Low Treewidth for Class-Simple Statewalks

The two scopes and the original measurements are as in v2. The v3 verifier checks root and statewalk IDs as strict JSON integers in both certificate layers. The sampling protocol and digest are archived in PREREG-EMP.md and PREREG-EMP.sha256.

## Bag notation and the reference program

Section 3.3 writes an entry as (S, pi, gamma). In stage2/extract.py the key consists of (sequence, counts). The sequence lists the selected bag vertices in order and its set is S. Counts are indexed by ascending bag class ID. A class's mask stores the triple (r, u, s) under MEMBER, USED, STATE respectively. The table value stores an integer cost scaled by the common denominator and a backpointer.

| Event in the paper | Branch of table_rows | How the candidate is formed |
| --- | --- | --- |
| Empty leaf | leaf | EMPTY at cost zero. |
| Introduce vertex | intro | Enforce the forced bit, enumerate all legal insertion slots or absence, and add a zero mask for a new class. |
| Introduce incidence | edge | Test selected endpoints and direction. A member edge sets MEMBER. An active class-to-position use sets USED and also STATE for the state input. A position-parent incidence enforces equality with no counter contribution. The member and state bits reject a second contribution. |
| Forget vertex | forget | Check the class terminal mask, project away the vertex and charge a selected e-node. |
| Join | join | Match sequences (hence both S and pi), reject duplicate MEMBER or STATE bits, take bitwise OR, and add the child prices. |

_compute_tables takes the minimum over candidates for each parent key. The three symbolic formulas for unary events and the binary join use the same partial counter operation.

## Additional replay evidence

The complete entry point is python reproduce.py. After all inherited checks, v3/release_checks.py runs the strict-ID regressions, compares the manuscript's three generated TikZ sources to the artifact graphs, enumerates the complete root-reachable feasible normal forms of every admitted body, and reruns 29 class-level MILPs and 174 concrete witness checks. The two-node fixture is v2/fixtures/rational.json. The reference price multisets, including multiplicities for equal-price choices, are in reference/v3/normal-forms.json. The per-body enumeration branches once per required class and rejects cyclic and state-unsafe selections. Runtime outputs are in v3-output/. Manuscript timers refer to the frozen reference/v2 trials. Below are the retained release notes and reproduction instructions.

# v2 reproduction and optimization scopes

Author: Yang Li (李阳). The current theorem and its revisions are documented in v2/PROOF-AUDIT.md. The stage1 notes, probe definition, original separation scripts and preregistration describe v1 and are retained as historical inputs.

The default CLI mode, --scope global, requires input state acyclicity. --scope simple permits state-class cycles and optimizes exactly over safe walks with distinct effect classes. Pass the same option to solve and verify. A simple infeasibility certificate is relative to that restricted domain. Pure nodes may depend directly on several effects in either mode. The state input of a usable non-Arg effectful node remains unique.

Run python reproduce.py from a fresh extraction using the pinned environment below. Its v2 steps run the revisit example, test rational output and certificate behavior, validate the root-closed separation, and remeasure every frozen default body. reference/v2/ contains the original v2 measurements and witnesses. The replay writes v2-output/ and compares per-body outcomes, not machine times. The exploratory study has 78 body observations in 72 snapshots. Each of 29 admitted bodies was solved three times by each end. Width and decomposition time refer to a verified min-fill decomposition. The original preregistered tables and original scope counts remain in reference/.

Full certificates include the optimization scope. A compact witness proves price and feasibility; on a simple claim the verifier additionally checks distinct state classes. Rational values are canonical exact strings, with arbitrary-length integer conversion handled locally. No system-wide digit-limit setting is changed.


# Exact Effect-Safe E-Graph Extraction at Low Treewidth for a Single State Chain

This companion artifact implements the exact algorithm, reconstructs its result, verifies both kinds of certificate, and reproduces the paper's validation and scope counts. The baseline is the C++ Tiger version from the pinned release of eggcc. Public program observations and synthetic graph comparisons are kept distinct.

## Clean reproduction

The reference environment is Linux x86-64 with Docker, 2 CPUs and 6 GiB of memory. The container uses Debian Bookworm, Python 3.12, a system C++17 compiler and the pinned packages in `requirements.txt`. Docker image construction requires access to the Python image registry, Debian packages and PyPI. The experimental run can use an isolated network. On a Linux host without Docker, use Python 3.12, a C++17 `g++`, GNU `timeout`, and a fresh extraction. Install the pinned requirements in a virtual environment, then run `python reproduce.py`.

From the extracted ZIP root:

~~~sh
docker build --no-cache -t effsafe-toplas-repro .
docker run --rm --network none --cpus 2 --memory 6g effsafe-toplas-repro
~~~

| Step run by `reproduce.py` | What is rebuilt | Expected output |
| --- | --- | --- |
| `python stage2/run_checks.py small` | Seeded instances checked against concrete-term enumeration and independent Z3 constraints | 512/512 generated and 32/32 fixed, exact values and feasibility all agree |
| `python stage2/run_checks.py medium` | Independently encoded SciPy/HiGHS MILPs | 12/12 with the same objective values |
| `python probe/check_separation.py`, then `python stage2/paper_statewalk_separation.py` | Width-two decompositions and fully materialized paper statewalk keys | 16, 256, and 65,536 keys for 4, 8, and 16 stages |
| Build the pinned C++ reader, `python stage3/measure.py study`, then `python stage3/summarize.py` | Reparse every archived solver-input snapshot, rebuild the region judgments, decompositions, witnessed costs, and compilation-derived scope aggregates | 24 programs, 104 body observations, roundtrip 9/26 in scope and 9/9 tied, default 0/78 in scope with 78 witnessed state-class cycles |
| Build the pinned C++ synthetic runner and `python stage2/run_native.py quality` with `EFFSAFE_TIGER_BIN` pointed at it | Statewalk DP and exact DAG costs for the synthetic comparison | 48 synthetic cases, 42 positive gaps, arithmetic mean relative to exact 8.45% |
| `stage2/cli.py` smoke checks | DAG membership, safety and cost, then full optimality certificate | Both verifications succeed |

The script compares per-case results to checked-in reference data and ends with `ALL REPRODUCTION CHECKS PASSED`. Empty and successful diagnostic rows are preserved. Measurements with timing fields can vary with the host. Redirect the Docker run to a log if you need to retain its console output. Leave off `--rm`, add a container name and use `docker cp` after the run to export additional per-case output from `/artifact/stage2/` or `/artifact/stage3/`.

The scope replay starts at immutable archived eggcc/Tiger input snapshots. It does not regenerate optimizer executions from Bril. The source Bril, pinned corpus selection and snapshot commands are also included for that upstream step. Use the exact eggcc release, run the default optimizer with `--egraph-out-dir`, and run `--run-mode check-extract-identical` with `stage3/capture_wrapper.sh` in front of the original Tiger binary. `PREREG-EMP.md` fixes the program order and both mode rules. The capture utility records hashes and fails if the preregistration digest changes. [Pinned compiler and upstream build instructions](https://github.com/egraphs-good/eggcc/tree/110794bf5509a02ad461233182d8f40fcc565fd3) · [Original archived compiler artifact](https://doi.org/10.5281/zenodo.21479729)

## File map and interfaces

- `stage2/extract.py` and `stage2/cli.py` implement exact extraction and validation. Input lists classes by type and nodes by owner, full symbol, ordered argument classes and exact nonnegative weight. A supplied decomposition names vertices in class, e-node, then argument-position order. Omitting it invokes min-fill.
- `stage2/run_checks.py`, `probe/compare_small.py` and `probe/fixtures.json` generate the frozen synthetic tests and independent oracle results.
- `reference/regions.csv` has one row per original body observation. `stage3/raw/` contains the frozen snapshots and corresponding Bril. `reference/region-index.json` names the observations rebuilt at those paths in replay. The original per-body decisions and state-cycle edge witnesses are in `reference/region-observations.json`. Summaries and historical timings are under `reference/`.
- `PREREG-EMP.md` and `PREREG-EMP.sha256` are original bytes, with hypothesis, scope, sampling and aggregation rules. `stage1/` specifies the proof, reconstruction and both certificates.
- `vendor/tiger/` contains the unmodified source files needed to compile the pinned reference. The redistributed eggcc input code and its C++ sources carry `vendor/eggcc-LICENSE`. Review the author-owned code's release terms before public archival.

The feasible DAG JSON witness is checkable given the same input. For full-table certificates, supply `--proof` to the solver and use the same verification command. These certify a computed optimum or infeasibility relative to the declared model.

~~~sh
python stage2/cli.py solve stage2/example-input.json --decomposition stage2/example-decomposition.json --proof --out result.json
python stage2/cli.py verify stage2/example-input.json result.json
~~~

