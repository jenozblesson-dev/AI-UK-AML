"""Builds the draft version 2 question files from pairs4-8.py and w4-8.py.
Usage: python build_v2.py <output folder> <folder with the version 1 qa files>
Checks: answers at most 300 characters, questions at most 200, every key fact
is in its answer, 8 new wordings per pair, and no question repeats anywhere,
including the version 1 sets. Nothing in version 1 is changed."""
import csv, os, runpy, sys, collections
out, v1 = sys.argv[1], sys.argv[2]
here = os.path.dirname(os.path.abspath(__file__))
os.makedirs(out, exist_ok=True)
norm = lambda q: " ".join(q.lower().rstrip("?. ").split())
seen = collections.Counter()
for f in ("practice-set-v1.csv", "check-set-v1.csv"):
    for r in csv.DictReader(open(os.path.join(v1, f), encoding="utf-8")):
        seen[norm(r["question"])] += 1
v1_count = sum(seen.values())
practice, check, counts, reword_md = [], [], [], []
for n in range(4, 9):
    d = runpy.run_path(os.path.join(here, "pairs%d.py" % n))
    W = runpy.run_path(os.path.join(here, "w%d.py" % n))["W"]
    CODE, DUTY, SLUG, P = d["CODE"], d["DUTY"], d["SLUG"], d["P"]
    codes = ["%s-%02d" % (CODE, i) for i in range(1, len(P) + 1)]
    assert set(W) == set(codes), set(W) ^ set(codes)
    rows = []
    for code, (q, a, s, k) in zip(codes, P):
        assert len(a) <= 300, (code, len(a))
        for kf in k.split("; "):
            assert kf.lower() in a.lower(), (code, kf)
        rows.append([code, DUTY, q, a, s, k, "waiting for approval"])
    with open(os.path.join(out, "base-pairs-%d-%s.csv" % (n, SLUG)), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["base_pair","duty","question","answer","source","key_facts","decision"]); w.writerows(rows)
    md = ["# UK AML version 2 draft: %d. %s" % (n, DUTY), "",
          "Written on 27 December 2026, from the Money Laundering Regulations 2017 and HMRC's guidance for all sectors as saved in `source-text-2026-12-26/`. %d base pairs. None is approved yet." % len(P), "",
          "**Key facts** are the words a right answer must contain. A program uses them to mark the check rounds.", ""]
    if d.get("NOTES"):
        md += ["**Points to check**", ""] + ["- " + x for x in d["NOTES"]] + [""]
    reword_md += ["## %s" % DUTY, ""]
    for code, (q, a, s, k) in zip(codes, P):
        md += ["## " + code, "", "**Question:** " + q, "", "**Answer:** " + a, "", "**Source:** " + s, "", "**Key facts:** " + k, ""]
        allq = [q] + W[code]
        for x in allq:
            assert len(x) <= 200, x
            seen[norm(x)] += 1
        reword_md += ["### " + code, "", "Answer: " + a, ""]
        for i, x in enumerate(allq[:8], 1):
            practice.append([code, DUTY, "P%d" % i, x, a, k, "waiting for approval"])
            reword_md.append("- P%d: %s" % (i, x))
        check.append([code, DUTY, "C1", allq[8], a, k, "waiting for approval"])
        reword_md += ["- C1 (check): " + allq[8], ""]
    open(os.path.join(out, "review-%d-%s.md" % (n, SLUG)), "w", encoding="utf-8").write("\n".join(md))
    counts.append((DUTY, len(P)))
dups = [q for q, c in seen.items() if c > 1]
assert not dups, dups
hdr = ["base_pair","duty","wording","question","answer","key_facts","decision"]
for name, rows in (("practice-set-v2-draft.csv", practice), ("check-set-v2-draft.csv", check)):
    with open(os.path.join(out, name), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(hdr); w.writerows(rows)
head = ["# UK AML version 2 draft: reworded questions", "",
        "Every wording keeps the draft answer of its pair and adds no new fact. P1 is the base question, P2 to P8 are practice wordings, C1 is the check wording. To change or remove one, give its pair and code, such as \"remove RA-04 P5\".", ""]
open(os.path.join(out, "review-9-reworded-questions.md"), "w", encoding="utf-8").write("\n".join(head + reword_md))
print("pairs per duty:", counts, "total", sum(c for _, c in counts))
print("practice", len(practice), "check", len(check), "all questions unique, including", v1_count, "version 1 questions")
