# -*- coding: utf-8 -*-
"""assemble_result.py - Assemble result.json from case.json + nanopubs + report.

Guarantees: every field named by case.json's output_contract appears in the
final result.json (value filled from the mapping below when possible, else
null and listed under `not_reported`); case_id is always echoed.

Usage:
  python assemble_result.py <case.json> <nanopubs.json> <report.json> <result.json>
Exit 0 ok; 2 usage/io. Stdlib only.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from case_contract import complete, fields, load, matches

# field-name (lowercased, substring) -> path into our working data
FIELD_MAP = [
    ("assertion",      lambda n, r: n.get("assertions")),
    ("nanopub",        lambda n, r: n.get("assertions")),
    ("claim",          lambda n, r: n.get("assertions")),
    ("evidence",       lambda n, r: [e for a in n.get("assertions", [])
                                     for e in a.get("evidence", [])]),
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
        properties = contract.get("properties")
        keys = list(properties if isinstance(properties, dict) else contract)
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
        if isinstance(contract, dict) and not matches(val, contract.get(key)):
            val = None
        if val is None:
            missing.append(key)
        out[key] = val
    return out, missing


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("case", "nanopubs", "report", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--fields", type=Path)
    args = parser.parse_args()
    case = load(args.case)
    nanopubs = load(args.nanopubs)
    try:
        report = load(args.report)
    except OSError:
        report = {"passed": None, "note": "validator not run"}
    stale = report.get("assertions_sha256") not in (None, sha256(args.nanopubs.read_bytes()).hexdigest())

    filled, _ = fill(fields(case), nanopubs, report)
    errors = report.get("n_errors", 0) or 0
    result = {
        **filled,
        "case_id": case.get("case_id") or case.get("id"),
        "nanopublications": nanopubs.get("assertions", []),
        "sources": [
            {**evidence, "assertion_id": assertion["id"],
             "source_file": assertion.get("provenance", {}).get("source_file")}
            for assertion in nanopubs.get("assertions", [])
            for evidence in assertion.get("evidence", [])
        ],
        "verification": {
            "passed": report.get("passed"),
            "n_errors": report.get("n_errors"),
            "n_warnings": report.get("n_warnings"),
            "details": report,
        },
        "uncertainty": nanopubs.get("uncertainty", []),
        "change_records": nanopubs.get("change_records", nanopubs.get("change_log", [])),
        "change_log": nanopubs.get("change_log", []),
    }
    status = nanopubs.get("run_status") or ("success" if report.get("passed") else "partial")
    reason = nanopubs.get("status_reason", "")
    if status == "success" and (errors or not report.get("passed") or stale):
        status = "partial"
    if status in {"success", "partial"} and not nanopubs.get("assertions"):
        status = "cannot_judge"
    issues = []
    if not report.get("passed"):
        issues.append(f"验证尚未通过（{errors} 项错误）" if errors else "验证尚未完成")
    if stale:
        issues.append("当前断言已变更，需重跑检查")
    result["status"] = status
    result["status_reason"] = "。".join(part for part in [reason, *issues] if part)
    result["not_reported"] = nanopubs.get("not_reported", [])
    result = complete(case, result, load(args.fields) if args.fields else None)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    print("OK status=%s contract_fields=%d errors=%d -> %s"
          % (result["status"], len(filled), errors, args.output))


if __name__ == "__main__":
    main()
