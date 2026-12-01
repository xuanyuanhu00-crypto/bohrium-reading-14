# -*- coding: utf-8 -*-
"""validate_nanopubs.py - Machine-check a nanopublication assertion file.

Usage: python validate_nanopubs.py <nanopubs.json> <pages.json> [report.json]
Exit: 0 = no errors (warnings allowed); 1 = >=1 error; 2 = usage/io.

Checks (see resources/assertion-rules.md and resources/evidence-criteria.md):
 E1 schema      required fields, types, controlled vocabularies
 E2 anchor      every evidence quote is verbatim-present on its cited page
                 (same normalization as locate_evidence.py); locator offsets,
                 if given, must match the located span
 E3 numbers     every numeric token in `statement` must appear in the union
                 of that assertion's evidence quotes (normalized)
 E4 strength    strong claim words in `statement` (prove/confirm/证实/证明/确定)
                 require non-hedged evidence wording; hedged statement words
                 (suggest/may/表明/初步/可能) may not be paired with
                 strength.level=established
 E5 duplicate   two assertions whose normalized statements overlap >=80%
                 (containment) are flagged as possible duplicates
 E6 provenance  doi (if present) matches 10.xxxx/...; year in [1900, 2100];
                 title and >=1 author required
 W1 minimal     evidence quote > 600 chars warns "evidence_span_large"
 W2 direct/indirect: support=indirect requires a non-empty evidence.note
"""
from decimal import Decimal
from hashlib import sha256
import json, re, sys
from pathlib import Path

from locate_evidence import normalize, spans

RELATIONS = ["has_property", "measured_as", "improves_over", "outperforms",
             "causes", "enables", "inhibits", "requires", "correlates_with",
             "is_a", "part_of", "other"]
STRENGTHS = ["established", "suggestive", "speculative"]
SUPPORTS = ["direct", "indirect"]
CONF = ["high", "medium", "low"]

STRONG = re.compile(r"\b(prove[sd]?|confirm[sd]?|demonstrate[sd]? conclusively|"
                    r"establish(?:es|ed)?)\b|证实|证明|确定了|确证", re.I)
HEDGE = re.compile(r"\b(suggest[sd]?|may|might|likely|possibly|potential(?:ly)?|"
                   r"appears? to|preliminary)\b|表明|初步|可能|有望|推测", re.I)
NUM = re.compile(r"(?<![a-z0-9_.+-])[+-]?\d+(?:\.\d+)?(?:e[+-]?\d+)?(?!\d|\.\d)", re.I)
DOI = re.compile(r"^10\.\d{4,9}/\S+$")

REQUIRED = ["id", "statement", "subject", "relation", "object", "strength",
            "evidence", "provenance", "confidence"]


def err(errors, aid, code, msg):
    errors.append({"assertion": aid, "code": code, "message": msg})


def warn(warnings, aid, code, msg):
    warnings.append({"assertion": aid, "code": code, "message": msg})


def check_one(a, npages, errors, warnings):
    if not isinstance(a, dict):
        err(errors, "<no id>", "E1", "entry is not an object")
        return
    aid = a.get("id", "<no id>")
    for k in REQUIRED:
        if k not in a:
            err(errors, aid, "E1", "missing required field: %s" % k)
    if "id" in a and not re.match(r"^NP-\S+-A\d{3}$", str(a.get("id", ""))):
        warn(warnings, aid, "E1", "id should match NP-<case>-A000 pattern")
    rel = a.get("relation")
    if rel is not None and rel not in RELATIONS:
        err(errors, aid, "E1", "relation '%s' not in controlled vocabulary "
                               "(resources/relation-vocabulary.md)" % rel)
    st = a.get("strength", {})
    if isinstance(st, dict) and st.get("level") not in STRENGTHS:
        err(errors, aid, "E1", "strength.level must be one of %s" % STRENGTHS)
    cf = a.get("confidence", {})
    if isinstance(cf, dict) and cf.get("level") not in CONF:
        err(errors, aid, "E1", "confidence.level must be one of %s" % CONF)
    for role in ("subject", "object"):
        v = a.get(role)
        if isinstance(v, dict) and not str(v.get("text", "")).strip():
            err(errors, aid, "E1", "%s.text is empty" % role)

    # --- provenance (E6) ---
    prov = a.get("provenance", {})
    if isinstance(prov, dict):
        if not str(prov.get("paper_title", "")).strip():
            err(errors, aid, "E6", "provenance.paper_title missing")
        if not prov.get("authors"):
            err(errors, aid, "E6", "provenance.authors missing or empty")
        y = prov.get("year")
        if y is not None and not (isinstance(y, int) and 1900 <= y <= 2100):
            err(errors, aid, "E6", "provenance.year implausible: %r" % (y,))
        doi = prov.get("doi")
        if doi and not DOI.match(str(doi)):
            err(errors, aid, "E6", "provenance.doi malformed: %s" % doi)

    # --- evidence (E2, W1, W2) ---
    ev = a.get("evidence", [])
    if not isinstance(ev, list) or not ev:
        err(errors, aid, "E2", "assertion has no evidence span")
        ev = []
    quotes_norm = []
    for j, e in enumerate(ev):
        tag = "%s/evidence[%d]" % (aid, j)
        if not isinstance(e, dict):
            err(errors, tag, "E1", "evidence entry is not an object")
            continue
        q = e.get("quote", "")
        pg = e.get("page")
        sup = e.get("support")
        if sup not in SUPPORTS:
            err(errors, tag, "E1", "support must be one of %s" % SUPPORTS)
        if sup == "indirect" and not str(e.get("note", "")).strip():
            warn(warnings, tag, "W2", "indirect evidence should carry a note "
                                      "explaining the inference step")
        if not isinstance(q, str) or not q.strip() or type(pg) is not int:
            err(errors, tag, "E2", "quote empty or page not an integer")
            continue
        if len(q.strip()) > 600:
            warn(warnings, tag, "W1", "evidence span >600 chars; check minimal "
                                      "sufficiency (evidence-criteria.md)")
        qn, _ = normalize(q)
        if len(qn) < 12:
            err(errors, tag, "E2", "quote too short to verify (<12 normalized "
                                   "chars)")
            continue
        pnorm, imap = npages.get(pg, ("", []))
        located = list(spans(pnorm, imap, qn))
        if not located:
            where = [p for p, (t, m) in npages.items() if qn in t]
            if where:
                err(errors, tag, "E2", "MISMATCH quote is on page(s) %s, not "
                                       "page %d" % (where, pg))
            else:
                err(errors, tag, "E2", "NOT FOUND quote absent from extracted "
                                       "text (paraphrase suspected)")
            continue
        loc = e.get("locator")
        if loc is not None and (not isinstance(loc, dict) or (loc.get("start"), loc.get("end")) not in located):
            err(errors, tag, "E2", "locator does not match any raw span on the quoted page (rerun locate_evidence.py)")
            continue
        quotes_norm.append(qn)

    # --- numbers (E3) ---
    stmt = str(a.get("statement", ""))
    haystack = " ".join(quotes_norm)
    evidence_numbers = {Decimal(token) for token in NUM.findall(haystack)}
    obj = a.get("object")
    value = obj.get("value") if isinstance(obj, dict) else None
    tokens = dict.fromkeys(NUM.findall(normalize(stmt)[0]) + NUM.findall(normalize(str(value))[0]))
    for tok in tokens:
        if Decimal(tok) not in evidence_numbers:
            err(errors, aid, "E3", "number '%s' in statement not found in its "
                                   "evidence quotes" % tok)

    # --- strength (E4) ---
    if isinstance(st, dict):
        wording = st.get("source_wording")
        if quotes_norm and isinstance(wording, str) and wording.strip() and all(
            normalize(wording)[0] not in quote for quote in quotes_norm
        ):
            warn(warnings, aid, "E4", "strength.source_wording is missing from the verified evidence spans")
        if STRONG.search(stmt) and HEDGE.search(haystack) \
                and not HEDGE.search(stmt):
            err(errors, aid, "E4", "statement uses strong wording but evidence "
                                   "is hedged; lower wording or mark strength "
                                   "suggestive")
        if st.get("level") == "established" and HEDGE.search(stmt):
            warn(warnings, aid, "E4", "strength=established but statement "
                                      "contains hedging words")


def stmt_key(s):
    return re.sub(r"[^0-9a-z一-鿿]", "", str(s).lower())


def stmt_tokens(s):
    """Word-level tokens (latin words/numbers or single CJK chars)."""
    return set(re.findall(r"[a-z0-9]+|[一-鿿]", str(s).lower()))


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(2)
    np_path, pages_path = sys.argv[1], sys.argv[2]
    report_path = sys.argv[3] if len(sys.argv) > 3 else None
    with open(np_path, encoding="utf-8") as f:
        data = json.load(f)
    with open(pages_path, encoding="utf-8") as f:
        doc = json.load(f)
    assertions = data if isinstance(data, list) else data.get("assertions", [])
    npages = {}
    for rec in doc["pages"]:
        npages[rec["page"]] = normalize(rec["text"])

    errors, warnings = [], []
    for a in assertions:
        check_one(a, npages, errors, warnings)

    # E5 duplicate detection: normalized containment or word-token Jaccard >= 0.8
    keys = [(a.get("id", "?"), stmt_key(a.get("statement", "")),
             stmt_tokens(a.get("statement", ""))) for a in assertions if isinstance(a, dict)]
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            (id1, k1, t1), (id2, k2, t2) = keys[i], keys[j]
            if id1 == id2 and id1 != "?":
                err(errors, id1, "E5", "assertion identifier is duplicated")
            if not k1 or not k2:
                continue
            short, long_ = (k1, k2) if len(k1) <= len(k2) else (k2, k1)
            jac = len(t1 & t2) / max(1, len(t1 | t2))
            if short in long_ or jac >= 0.8:
                warn(warnings, "%s+%s" % (id1, id2), "E5",
                     "possible duplicate assertions; merge or differentiate "
                     "scope/conditions")

    report = {
        "assertions_sha256": sha256(Path(np_path).read_bytes()).hexdigest(),
        "n_assertions": len(assertions),
        "n_errors": len(errors),
        "n_warnings": len(warnings),
        "errors": errors,
        "warnings": warnings,
        "passed": not errors,
    }
    txt = json.dumps(report, ensure_ascii=False, indent=1)
    if report_path:
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(txt)
    print(txt)
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
