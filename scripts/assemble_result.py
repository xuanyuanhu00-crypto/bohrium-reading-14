# -*- coding: utf-8 -*-
"""assemble_result.py - Assemble result.json from case.json + nanopubs + report.

Guarantees: every field named by case.json's output_contract appears in the
final result.json (value filled from the mapping below when possible, else
null and listed under `not_reported`); case_id is always echoed.

Usage:
  python assemble_result.py <case.json> <nanopubs.json> <report.json> <result.json>
Exit 0 ok; 2 usage/io. Stdlib only.
"""
import json, sys

# field-name (lowercased, substring) -> path into our working data
FIELD_MAP = [
    ("assertion",      lambda n, r: n.get("assertions")),
    ("nanopub",        lambda n, r: n.get("assertions")),
    ("claim",          lambda n, r: n.get("assertions")),
    ("evidence",       lambda n, r: [[e for a in n.get("assertions", [])
                                      for e in a.get("evidence", [])]]),
    ("source",         lambda n, r: [a.get("provenance")
                                     for a in n.get("assertions", [])]),
    ("provenance",     lambda n, r: [a.get("provenance")
                                     for a in n.get("assertions", [])]),
    ("verification",   lambda n, r: r),
    ("uncertaint",     lambda n, r: n.get("uncertainty", [])),
    ("status",         lambda n, r: n.get("run_status")),
    ("answer",         lambda n, r: n.get("answers")),
    ("result",         lambda n, r: n.get("assertions")),
]


def fill(contract, nanopubs, report):
    """Return (filled_dict, missing_list)."""
    if isinstance(contract, dict):
        keys = list(contract.keys())
    elif isinstance(contract, list):
        keys = [k if isinstance(k, str) else k.get("name", str(k))
                for k in contract]
    else:
        return {}, []
    out, missing = {}, []
    for key in keys:
        lk = str(key).lower()
        val = None
        for pat, fn in FIELD_MAP:
            if pat in lk:
                try:
                    val = fn(nanopubs, report)
                except Exception:
                    val = None
                break
        if val is None:
            missing.append(key)
        out[key] = val
    return out, missing


def main():
    if len(sys.argv) != 5:
        print(__doc__)
        sys.exit(2)
    case_path, np_path, rep_path, out_path = sys.argv[1:5]
    with open(case_path, encoding="utf-8") as f:
        case = json.load(f)
    with open(np_path, encoding="utf-8") as f:
        nanopubs = json.load(f)
    try:
        with open(rep_path, encoding="utf-8") as f:
            report = json.load(f)
    except OSError:
        report = {"passed": None, "note": "validator not run"}

    contract = case.get("output_contract") or case.get("outputContract") or {}
    filled, missing = fill(contract, nanopubs, report)
    errors = report.get("n_errors", 0) or 0
    status = nanopubs.get("run_status") or (
        "success" if report.get("passed") else
        ("partial" if nanopubs.get("assertions") else "cannot_judge"))
    if errors:
        status = "partial"

    result = {
        "case_id": case.get("case_id") or case.get("id"),
        "status": status,
        **filled,
        "nanopublications": nanopubs.get("assertions", []),
        "verification": {
            "passed": report.get("passed"),
            "n_errors": report.get("n_errors"),
            "n_warnings": report.get("n_warnings"),
            "details": report,
        },
        "not_reported": missing + nanopubs.get("not_reported", []),
        "uncertainty": nanopubs.get("uncertainty", []),
        "change_log": nanopubs.get("change_log", []),
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    print("OK status=%s contract_fields=%d unfilled=%d errors=%d -> %s"
          % (status, len(filled), len(missing), errors, out_path))
    if missing:
        print("unfilled contract fields (set by hand or mark 未报告): %s"
              % missing)


if __name__ == "__main__":
    main()
