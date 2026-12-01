# -*- coding: utf-8 -*-
"""locate_evidence.py - Locate a verbatim evidence quote inside pages.json.

Given a quote (argument or @file), find every page whose extracted text
contains it and report character offsets. Matching is normalization-tolerant:
case-folded, all whitespace collapsed, common PDF ligatures and hyphenation
artifacts removed. Offsets refer to the *raw* page text in pages.json so a
reviewer can open pages.json and see the span directly.

Usage:
  python locate_evidence.py <pages.json> "<quote>"
  python locate_evidence.py <pages.json> @quote.txt
Exit: 0 found on >=1 page; 1 not found; 2 usage/io error.
Output (stdout, JSON): {"found": bool, "matches": [{page, start, end}], ...}
"""
import json, os, re, sys, unicodedata

LIGATURES = {"ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl",
             "‐": "-", "‑": "-", "–": "-", "—": "-", "−": "-"}


def normalize(s):
    """Return (normalized_string, index_map) where index_map[i] is the raw
    index that normalized char i came from."""
    for k, v in LIGATURES.items():
        s = s.replace(k, v)
    s = unicodedata.normalize("NFKC", s)
    out, imap = [], []
    i = 0
    while i < len(s):
        c = s[i]
        # drop soft hyphen and hyphen+newline line-break artifacts
        if c == "­":
            i += 1
            continue
        if c == "-" and i + 1 < len(s) and s[i + 1] in "\r\n":
            i += 2
            continue
        if c.isspace():
            if out and out[-1] != " ":
                out.append(" ")
                imap.append(i)
            i += 1
            continue
        out.append(c.lower())
        imap.append(i)
        i += 1
    # strip trailing space
    if out and out[-1] == " ":
        out.pop(); imap.pop()
    return "".join(out), imap


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    pages_path, quote_arg = sys.argv[1], sys.argv[2]
    if quote_arg.startswith("@"):
        path = quote_arg[1:]
        if not os.path.isfile(path):
            print("ERROR: quote file not found: %s" % path)
            sys.exit(2)
        with open(path, encoding="utf-8") as f:
            quote = f.read()
    else:
        quote = quote_arg
    with open(pages_path, encoding="utf-8") as f:
        doc = json.load(f)
    qnorm, _ = normalize(quote)
    if len(qnorm) < 12:
        print(json.dumps({"found": False,
                          "error": "quote too short after normalization (<12 chars); "
                                   "use a longer verbatim span"}))
        sys.exit(1)
    matches = []
    for rec in doc["pages"]:
        pnorm, imap = normalize(rec["text"])
        pos = pnorm.find(qnorm)
        while pos >= 0:
            raw_start = imap[pos]
            raw_end = imap[pos + len(qnorm) - 1] + 1
            matches.append({"page": rec["page"],
                            "start": raw_start, "end": raw_end})
            pos = pnorm.find(qnorm, pos + 1)
    result = {
        "found": bool(matches),
        "quote_chars": len(quote.strip()),
        "quote_normalized_chars": len(qnorm),
        "matches": matches,
    }
    if matches:
        first = matches[0]
        result["hint"] = ("use page=%d, start=%d, end=%d in the assertion's "
                          "evidence.locator" % (first["page"], first["start"],
                                                first["end"]))
    else:
        result["hint"] = ("quote not verbatim-present; copy the span again from "
                          "pages.json without paraphrasing, or shorten it")
    print(json.dumps(result, ensure_ascii=False, indent=1))
    sys.exit(0 if matches else 1)


if __name__ == "__main__":
    main()
