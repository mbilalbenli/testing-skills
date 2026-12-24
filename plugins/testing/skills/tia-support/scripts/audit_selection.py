#!/usr/bin/env python3
"""Compare a frozen impact plan with independent results. Read JSON, write JSON, run no tests."""

import argparse
import json
import sys
from pathlib import Path


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identifier(value):
    require(isinstance(value, str) and value.strip() and value == value.strip(),
            "Use nonempty, trimmed string IDs and fingerprints")
    return value


def unique_ids(values, label):
    require(isinstance(values, list), f"{label} must be an array")
    ids = {identifier(item) for item in values}
    require(len(ids) == len(values), f"Duplicate ID in {label}")
    return ids


def audit(plan, run):
    require(isinstance(plan, dict) and isinstance(run, dict), "Expected two JSON objects")
    require(identifier(plan["snapshot"]) == identifier(run["snapshot"]),
            "Plan and audit snapshots differ")
    inventory = unique_ids(plan["inventory"], "inventory")
    require(inventory, "The discovered inventory is empty")
    selected = unique_ids(plan["selected"], "selected")
    require(selected <= inventory, "Selection contains tests outside the inventory")
    rows = run["results"]
    require(isinstance(rows, list), "results must be an array")
    passed, failed, unknown = set(), set(), set()
    seen = set()
    for row in rows:
        require(isinstance(row, dict), "Each result needs an id and status")
        test, status = identifier(row["id"]), row["status"]
        require(test in inventory, f"Unexpected test ID {test}")
        require(test not in seen, f"Repeated result for {test}. Normalize retries first.")
        seen.add(test)
        if status == "passed":
            passed.add(test)
        elif status == "failed":
            failed.add(test)
        elif status in ("skipped", "cancelled", "flaky", "error", "unknown"):
            unknown.add(test)
        else:
            raise ValueError(f"Unrecognized status for {test}")
    absent = inventory - seen
    misses = failed - selected
    complete = not (absent or unknown)
    return {
        "snapshot": plan["snapshot"],
        "inventory_count": len(inventory),
        "selected_count": len(selected),
        "selection_fraction": len(selected) / len(inventory),
        "passed_count": len(passed),
        "failed_count": len(failed),
        "missed_failures": sorted(misses),
        "unresolved": sorted(unknown),
        "absent": sorted(absent),
        "complete": complete,
        "failure_recall": len(failed & selected) / len(failed) if complete and failed else None,
        "finding": "miss" if misses else "incomplete" if not complete else
                   "no_failures_to_measure" if not failed else "all_observed_failures_selected",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("run", type=Path)
    args = parser.parse_args()
    try:
        result = audit(*(json.loads(p.read_text(encoding="utf-8")) for p in (args.plan, args.run)))
    except (OSError, KeyError, ValueError, TypeError) as error:
        print(json.dumps({"finding": "invalid_input", "detail": str(error)}), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result["missed_failures"]:
        return 1
    return 0 if result["complete"] else 2


if __name__ == "__main__":
    sys.exit(main())
