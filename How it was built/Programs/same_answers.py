"""Story 12, part 2: the same-answer check for the web page (UK-WEB-02).

Run it from the project folder, after export_site.py, with:
    python same_answers.py

What it does, in plain words:
1. Takes the answers the laptop already gave: the 203 check questions of round 2
   (Trained model and results/round-2/check-results.csv) and the 50 final questions
   (Trained model and results/final/final-answers.csv). Nothing is answered again in Python.
2. Adds four questions that must get the topic check's fixed replies.
3. Serves the site folder on http://127.0.0.1:8041 (this laptop only) and opens
   a check page in the browser. The check page loads the web model and asks
   every question there, timing each answer.
4. Compares the browser's answers with the laptop's, word for word, and writes
   Trained model and results/site-check/same-answers.md and same-answers.json.

Pass = every answer the same. The browser window can be closed afterwards.
"""
import argparse
import csv
import json
import shutil
import subprocess
import sys
import threading
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from places import RESULTS_FOLDER

PROJECT = Path(__file__).resolve().parent
PORT = 8041

CHECK_PAGE = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>UK AML same-answer check</title></head>
<body style="font:16px system-ui;margin:2em"><h1>UK AML same-answer check</h1><p id="s">Loading the model…</p>
<script src="ukaml.js"></script><script>
(async () => {
  const s = document.getElementById("s");
  const qs = await (await fetch("check-questions.json")).json();
  const t0 = performance.now();
  const uk = await UKAML.loadFrom("./");
  const loadSeconds = (performance.now() - t0) / 1000;
  const out = [];
  for (let i = 0; i < qs.length; i++) {
    s.textContent = "Asking question " + (i + 1) + " of " + qs.length + "…";
    await new Promise(r => setTimeout(r, 0));
    const t = performance.now();
    const r = uk.ask(qs[i].question);
    out.push({reply: r.reply, kind: r.kind, seconds: (performance.now() - t) / 1000});
  }
  await fetch("result", {method: "POST", body: JSON.stringify({load_seconds: loadSeconds, browser: navigator.userAgent, answers: out})});
  s.textContent = "Done. The results are in Trained model and results\\\\site-check\\\\same-answers.md. You can close this window.";
})().catch(e => { document.getElementById("s").textContent = "Stopped: " + e; fetch("result", {method: "POST", body: JSON.stringify({error: String(e)})}); });
</script></body></html>"""

# Each has none of the 867 topic words, so the laptop gives the fixed reply.
OFF_TOPIC = ["What is the weather in London today?", "What is the capital of France?",
             "How tall is Mount Everest?", "Tell me a joke about cats."]


def laptop_answers(round_number):
    rows = []
    with open(RESULTS_FOLDER / f"round-{round_number}" / "check-results.csv", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r.get("model_answer") is None or r["base_pair"].startswith("score:"):
                continue                         # the score lines at the end of the file are not questions
            rows.append({"set": "check", "id": r["base_pair"], "question": r["question"], "expected": r["model_answer"]})
    with open(RESULTS_FOLDER / "final" / "final-answers.csv", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            rows.append({"set": "final", "id": r["final_no"], "question": r["question"], "expected": r["model_answer"]})
    return rows


def off_topic_rows():
    from topic import FIXED_REPLY
    return [{"set": "topic check", "id": f"T{i + 1}", "question": q, "expected": FIXED_REPLY}
            for i, q in enumerate(OFF_TOPIC)]


def compare(rows, result):
    answers = result["answers"]
    if len(answers) != len(rows):
        raise SystemExit(f"The browser sent {len(answers)} answers for {len(rows)} questions.")
    for row, a in zip(rows, answers):
        row["browser"] = a["reply"]
        row["seconds"] = round(a["seconds"], 3)
        row["same"] = a["reply"] == row["expected"]
    return rows


def report(rows, result, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    same = sum(r["same"] for r in rows)
    model_secs = sorted(r["seconds"] for r in rows if r["set"] != "topic check")
    lines = ["# Same-answer check for the web page", "",
             f"- Result: **{same} of {len(rows)} answers the same** "
             f"({'PASS' if same == len(rows) else 'NOT PASSED'}: every answer must be the same).",
             f"- Browser: {result.get('browser', '?')}",
             f"- Loading the model in the browser: {result.get('load_seconds', 0):.1f} seconds",
             f"- Seconds per answer from the model: fastest {model_secs[0]:.2f}, middle "
             f"{model_secs[len(model_secs) // 2]:.2f}, slowest {model_secs[-1]:.2f}", ""]
    for name in ("check", "final", "topic check"):
        part = [r for r in rows if r["set"] == name]
        lines.append(f"- {name}: {sum(r['same'] for r in part)} of {len(part)} the same")
    diffs = [r for r in rows if not r["same"]]
    if diffs:
        lines += ["", "## Answers that differ", ""]
        for r in diffs:
            lines += [f"### {r['id']}: {r['question']}", "", f"- Laptop: {r['expected']}", f"- Browser: {r['browser']}", ""]
    (out_dir / "same-answers.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out_dir / "same-answers.json").write_text(json.dumps({"same": same, "total": len(rows),
                                                           "browser": result.get("browser"),
                                                           "load_seconds": result.get("load_seconds"),
                                                           "rows": rows}, indent=1, ensure_ascii=False),
                                               encoding="utf-8")
    return same


def open_browser(url, profile):
    """Microsoft Edge without a window where it can be found; otherwise the normal browser."""
    for edge in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                 r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"):
        if Path(edge).exists():
            return subprocess.Popen([edge, "--headless=new", "--disable-gpu", "--no-first-run",
                                     f"--user-data-dir={profile}", url])
    webbrowser.open(url)
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description="Same-answer check for the UK AML web page")
    parser.add_argument("--round", type=int, default=2)
    parser.add_argument("--site", default=str(PROJECT / "site"))
    parser.add_argument("--out", default=str(RESULTS_FOLDER / "site-check"))
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--no-browser", action="store_true", help="only print the address (used by the tests)")
    parser.add_argument("--rows", help="a JSON file of rows instead of the laptop's answers (used by the tests)")
    args = parser.parse_args(argv)
    site = Path(args.site)
    if not (site / "model.bin").exists():
        raise SystemExit("Run export_site.py first: site/model.bin is missing.")
    rows = json.loads(Path(args.rows).read_text(encoding="utf-8")) if args.rows else laptop_answers(args.round) + off_topic_rows()
    (site / "check-questions.json").write_text(json.dumps([{"question": r["question"]} for r in rows]), encoding="utf-8")
    (site / "check.html").write_text(CHECK_PAGE, encoding="utf-8")

    done = threading.Event()
    result = {}

    class Handler(SimpleHTTPRequestHandler):
        def do_POST(self):
            if self.path != "/result":
                self.send_error(404)
                return
            length = int(self.headers.get("Content-Length", 0))
            result.update(json.loads(self.rfile.read(length)))
            self.send_response(204)
            self.end_headers()
            done.set()

        def log_message(self, *a):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", args.port), partial(Handler, directory=str(site)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/check.html"
    print(f"Asking {len(rows)} questions in the browser: {url}", flush=True)
    browser = None if args.no_browser else open_browser(url, Path(args.out).resolve() / "edge-profile")
    try:
        if not done.wait(timeout=3600):
            raise SystemExit("No result from the browser within an hour.")
    finally:
        server.shutdown()
        if browser:
            browser.terminate()
        for name in ("check-questions.json", "check.html"):
            (site / name).unlink(missing_ok=True)
        shutil.rmtree(Path(args.out).resolve() / "edge-profile", ignore_errors=True)
    if "error" in result:
        raise SystemExit(f"The browser stopped: {result['error']}")
    rows = compare(rows, result)
    same = report(rows, result, Path(args.out))
    print(f"{same} of {len(rows)} answers the same. Report: {Path(args.out) / 'same-answers.md'}")
    return 0 if same == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
