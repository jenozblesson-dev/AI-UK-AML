"""Writes one duty's base pairs as a CSV (the data) and a review file.
Usage: makeduty.py <out folder> <pairs file .py defining CODE, NUM, DUTY, SLUG, NOTES, P>"""
import csv, sys, os, runpy
out = sys.argv[1]; d = runpy.run_path(sys.argv[2])
CODE, NUM, DUTY, SLUG, NOTES, P = d["CODE"], d["NUM"], d["DUTY"], d["SLUG"], d["NOTES"], d["P"]
os.makedirs(out, exist_ok=True)
qs = set()
with open(os.path.join(out, "base-pairs-%d-%s.csv" % (NUM, SLUG)), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["base_pair","duty","question","answer","source","key_facts","decision"])
    for i,(q,a,s,k) in enumerate(P,1):
        assert len(a) <= 300, (i, len(a)); assert len(q) <= 200, i; assert q not in qs, q; qs.add(q)
        for kf in k.split("; "): assert kf.lower() in a.lower(), (i, kf)
        w.writerow(["%s-%02d" % (CODE, i), DUTY, q, a, s, k, "waiting"])
md = ["# UK AML practice questions: %d. %s" % (NUM, DUTY), "", d["INTRO"], "",
      "**Key facts** are the words a right answer must contain. A program uses them to mark the check rounds.", ""]
if NOTES: md += ["**Points to check**", ""] + ["- " + n for n in NOTES] + [""]
for i,(q,a,s,k) in enumerate(P,1):
    md += ["## %s-%02d" % (CODE, i), "", "**Question:** " + q, "", "**Answer:** " + a, "", "**Source:** " + s, "", "**Key facts:** " + k, ""]
open(os.path.join(out, "review-%d-%s.md" % (NUM, SLUG)), "w", encoding="utf-8").write("\n".join(md))
print(len(P), "pairs; longest answer", max(len(a) for _,a,_,_ in P))
