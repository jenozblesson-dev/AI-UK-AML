import sys, re, html, time, urllib.request, json, os
out = sys.argv[1]
UA = {"User-Agent": "uk-aml-practice-question-check/0.1 (one-off read)"}
def get(u):
    for i in range(4):
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120)
            if r.status == 202: time.sleep(20); continue
            return r.read()
        except Exception as e:
            err = e; time.sleep(3)
    print("FAIL", u); return b""
def text_of(s):
    s = re.sub(r"(?is)<(script|style|head)[^>]*>.*?</\1>", " ", s)
    s = re.sub(r"(?i)</(p|li|h\d|div|tr)>|<br\s*/?>", "\n", s)
    s = re.sub(r"(?s)<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"[ \t\xa0]+", " ", s)
    return re.sub(r"\n\s*\n+", "\n", s).strip()
for reg in ["27","28","29","30","30A","31","32","33","34","35","36","37","38","39","40","18","19","20","21","24","3","4","86"]:
    b = get("https://www.legislation.gov.uk/uksi/2017/692/regulation/%s/data.htm" % reg)
    open(os.path.join(out, "mlr_reg_%s.txt" % reg), "w").write(text_of(b.decode("utf-8","ignore"))); time.sleep(1.2)
    print("reg", reg, len(b), flush=True)
base = "https://www.gov.uk/api/content/hmrc-internal-manuals/anti-money-laundering-guidance-for-supervised-businesses"
j = json.loads(get(base))
for g in j["details"]["child_section_groups"]:
    for c in g["child_sections"]:
        sid = c["section_id"].lower()
        if not re.match(r"amlg1\d", sid): continue
        d = json.loads(get("https://www.gov.uk/api/content" + c["base_path"]))
        t = text_of(d["details"].get("body") or "")
        open(os.path.join(out, "hmrc_%s.txt" % sid), "w").write(d.get("title","") + "\n" + t); time.sleep(0.6)
        print(sid, len(t), d.get("public_updated_at","")[:10], flush=True)
