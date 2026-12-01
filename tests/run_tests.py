# -*- coding: utf-8 -*-
"""run_tests.py - Self-contained smoke tests for nanopub-extract (synthetic).

Uses an INVENTED two-page document (no real paper) so the tests run anywhere.
Case A (positive): 2 assertions that must pass all checks (exit 0).
Case B (negative): fabricated quote / fabricated number / malformed DOI /
missing indirect note must be caught (exit 1 with E2, E3, E6, W2).

Usage: python tests/run_tests.py
"""
import json, os, subprocess, sys, tempfile

BASE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(BASE, "..", "scripts")
PAGES = {
    "source": "synthetic-test-doc.txt", "extractor": "synthetic",
    "n_pages": 2, "total_chars": 0, "low_text_pages": [],
    "pages": [
        {"page": 1, "chars": 0, "text":
         "Synthetic Study of Alloy X.\n"
         "Abstract. Alloy X achieves an energy density of\n"
         "320 Wh/kg at room temperature, improving over the commercial\n"
         "benchmark by 18%. We propose that the effect arises from grain\n"
         "boundary engineering."},
        {"page": 2, "chars": 0, "text":
         "3. Results. Cyclic tests show 92% capacity retention after\n"
         "500 cycles at 1C, suggesting good durability."},
    ],
}
PAGES["pages"][0]["chars"] = len(PAGES["pages"][0]["text"])
PAGES["pages"][1]["chars"] = len(PAGES["pages"][1]["text"])
PAGES["total_chars"] = PAGES["pages"][0]["chars"] + PAGES["pages"][1]["chars"]

PROV = {"paper_title": "Synthetic Study of Alloy X", "authors": ["Test Author"],
        "year": 2026, "journal": "Journal of Synthetic Tests",
        "doi": "10.0000/synthetic.test.2026", "version": "published",
        "source_file": "synthetic-test-doc.txt",
        "extraction": {"extractor": "synthetic", "n_pages": 2}}

GOOD = [
    {"id": "NP-syn-A001",
     "statement": "Alloy X achieves an energy density of 320 Wh/kg at room temperature.",
     "statement_lang": "en",
     "subject": {"text": "Alloy X", "type": "material"},
     "relation": "measured_as",
     "object": {"text": "energy density", "value": 320, "unit": "Wh/kg"},
     "qualifiers": {"conditions": "at room temperature"},
     "strength": {"level": "established", "source_wording": "achieves"},
     "evidence": [{"quote": "Alloy X achieves an energy density of\n"
                            "320 Wh/kg at room temperature",
                   "page": 1, "section": "Abstract", "support": "direct"}],
     "provenance": PROV,
     "confidence": {"level": "high", "basis": "direct evidence, number match"},
     "flags": []},
    {"id": "NP-syn-A002",
     "statement": "Alloy X shows 92% capacity retention after 500 cycles at 1C.",
     "statement_lang": "en",
     "subject": {"text": "Alloy X", "type": "material"},
     "relation": "measured_as",
     "object": {"text": "capacity retention", "value": 92, "unit": "%"},
     "qualifiers": {"conditions": "after 500 cycles at 1C"},
     "strength": {"level": "established", "source_wording": "show"},
     "evidence": [{"quote": "Cyclic tests show 92% capacity retention after\n"
                            "500 cycles at 1C",
                   "page": 2, "section": "3", "support": "direct"}],
     "provenance": PROV,
     "confidence": {"level": "high", "basis": "direct evidence"},
     "flags": []},
]

BAD = [
    dict(GOOD[0], id="NP-syn-A900",
         statement="Alloy X achieves an energy density of 999 Wh/kg.",
         evidence=[{"quote": "Alloy X is the best material ever discovered.",
                    "page": 1, "support": "indirect"}]),          # E2+E3+W2
    dict(GOOD[1], id="NP-syn-A901", relation="is_better_than"),    # E1
    dict(GOOD[0], id="NP-syn-A902", statement="Alloy X may possibly achieve 320 Wh/kg.",
         strength={"level": "established", "source_wording": "may"}),  # E4/W
    dict(GOOD[0], id="NP-syn-A903",
         provenance=dict(PROV, doi="not-a-doi")),                  # E6
]


def run_validator(data, pages_path):
    np = os.path.join(tempfile.mkdtemp(), "np.json")
    with open(np, "w", encoding="utf-8") as f:
        json.dump({"assertions": data}, f, ensure_ascii=False)
    r = subprocess.run([sys.executable,
                        os.path.join(SCRIPTS, "validate_nanopubs.py"),
                        np, pages_path],
                       capture_output=True, text=True)
    return r.returncode, json.loads(r.stdout)


def main():
    tmp = tempfile.mkdtemp(prefix="np-selftest-")
    pages_path = os.path.join(tmp, "pages.json")
    with open(pages_path, "w", encoding="utf-8") as f:
        json.dump(PAGES, f, ensure_ascii=False)

    # locate_evidence must find the line-broken quote
    q = "Alloy X achieves an energy density of\n320 Wh/kg at room temperature"
    r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "locate_evidence.py"),
                        pages_path, q], capture_output=True, text=True)
    assert r.returncode == 0, "locate_evidence failed: %s" % r.stdout
    m = json.loads(r.stdout)["matches"][0]
    assert m["page"] == 1, "wrong page: %s" % m
    print("locate_evidence: OK (line-broken quote found on page 1)")

    rc, rep = run_validator(GOOD, pages_path)
    assert rc == 0 and rep["passed"], "positive case failed: %s" % rep
    print("positive case: OK (%d assertions, 0 errors)" % rep["n_assertions"])

    rc, rep = run_validator(BAD, pages_path)
    codes = {e["code"] for e in rep["errors"]}
    wcodes = {w["code"] for w in rep["warnings"]}
    assert rc == 1, "negative case should fail"
    assert {"E1", "E2", "E3", "E6"} <= codes, "missing errors: %s" % codes
    assert "W2" in wcodes, "missing W2: %s" % wcodes
    print("negative case: OK (caught %s)" % sorted(codes))

    print("ALL TESTS PASSED")


if __name__ == "__main__":
    main()
