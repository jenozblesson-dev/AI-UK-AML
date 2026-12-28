"""Builds the practice and check sets from the approved base pairs and the wordings.
Practice: the approved question plus new wordings 1-7. Check: new wording 8. Answers are always the approved answer."""
import csv, sys, os, collections
sys.path.insert(0, "/tmp/qa")
import w1, w2, w3
QA = sys.argv[1]
W = {**w1.W, **w2.W, **w3.W}
files = ["base-pairs-1-customer-due-diligence.csv","base-pairs-2-enhanced-due-diligence.csv","base-pairs-3-politically-exposed-persons.csv"]
pairs = []
for f in files:
    for r in csv.DictReader(open(os.path.join(QA, f), encoding="utf-8")):
        assert r["decision"].startswith("approved"), r["base_pair"]
        pairs.append(r)
assert len(pairs) == 76 and set(W) == {r["base_pair"] for r in pairs}
seen = collections.Counter()
practice, check = [], []
for r in pairs:
    qs = W[r["base_pair"]]
    assert len(qs) == 8
    allq = [r["question"]] + qs
    for q in allq:
        assert len(q) <= 200, q
        seen[q.strip().lower().rstrip("?")] += 1
    for i, q in enumerate(allq[:8], 1):
        practice.append((r["base_pair"], r["duty"], f"P{i}", q, r["answer"], r["key_facts"]))
    check.append((r["base_pair"], r["duty"], "C1", allq[8], r["answer"], r["key_facts"]))
dups = [q for q, n in seen.items() if n > 1]
assert not dups, dups
hdr = ["base_pair","duty","wording","question","answer","key_facts"]
for name, rows in (("practice-set-v1.csv", practice), ("check-set-v1.csv", check)):
    with open(os.path.join(QA, name), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(hdr); w.writerows(rows)
print("practice", len(practice), "check", len(check), "unique questions", len(seen))
