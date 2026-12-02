"""Fully saturated Alg. 2, specialized to the probe's read-only separation family."""
import json
from pathlib import Path
from statistics import median
from time import perf_counter

HOME = Path(__file__).resolve().parent


def full_table(m):
    # In this family Append/ExtractMap adds one projection and all successors
    # have no pure prerequisites; use an exact bitset for the pure class set.
    # The two intermediate effectful classes each inherit all previous keys.
    # The joined effectful state class has the union of both maps. Store the
    # least prefix cost for each key, as in (e-class, extractable set) DP.
    dp = {0: 1}  # Arg + Arg.state, using the native synthetic tariff
    processed = 2
    for i in range(m):
        chosen = {}
        for key, cost in dp.items():
            for bit in (0, 1):
                read_key = key | (1 << (2*i+bit))
                read_cost = cost + 500
                old = chosen.get(read_key)
                if old is None or read_cost + 1 < old:
                    chosen[read_key] = read_cost + 1
        processed += 2*len(chosen)  # intermediate read classes and reconvergence
        dp = chosen
    assert len(dp) == 2**m
    assert all(sum((key >> (2*i)) & 3 == x for x in (1,2)) == 1
               for key in (min(dp), max(dp)) for i in range(m))
    return min(dp.values()), len(dp), processed


if __name__ == "__main__":
    data = []
    for m in (2, 4, 6, 8, 10, 12, 14, 16):
        runs = []
        for _ in range(3):
            start = perf_counter()
            cost, largest, processed = full_table(m)
            runs.append(perf_counter()-start)
        assert cost == 1+501*m
        data.append({"m": m, "fully_saturated_root_keys": largest,
                     "all_keys_including_intermediate": processed,
                     "cost": cost, "seconds": runs, "median": median(runs)})
    (HOME/"paper-statewalk-saturation.json").write_text(json.dumps(data, indent=2)+"\n", encoding="utf-8")
    print("fully saturated keys", data[0]["fully_saturated_root_keys"],
          "to", data[-1]["fully_saturated_root_keys"])

