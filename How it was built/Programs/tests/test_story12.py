"""Tests for story 12: the web page files and the same-answer check, with a small pretend model.

The pretend model has random numbers, made large so that its top guesses are clear.
Its answers are nonsense, but the browser must give exactly the same nonsense as PyTorch.
Needs Node.js for the JavaScript tests and Playwright for the browser tests; they are skipped without them.
"""
import csv
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

import torch

import answering
import chat
import export_site
import same_answers
import topic
from model import UKAMLModel
from word_pieces import WordPieces, build

PROJECT = Path(__file__).resolve().parent.parent
QA = PROJECT.parent / "Training questions"


def node_ok(module=None):
    try:
        code = f"require('{module}')" if module else "0"
        return subprocess.run(["node", "-e", code], capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def check_questions(n):
    with open(QA / "check-set-v1.csv", encoding="utf-8") as f:
        return [r["question"] for r in csv.DictReader(f)][:n]


class WebFiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        text = (QA / "practice-set-v1.csv").read_text(encoding="utf-8")[:40000]
        text += " Question: Answer: " + "".join(chr(c) for c in range(32, 127)) + "£\n"
        cls.data = build(text, 300)
        cls.wp = WordPieces(cls.data)
        cls.context = 24                     # small, so that the moving window is tested too
        torch.manual_seed(0)
        cls.model = UKAMLModel(len(cls.wp), 48, 2, 4, cls.context, 0.0)
        with torch.no_grad():
            for p in cls.model.parameters():
                p.mul_(15)
        cls.model.eval()
        torch.save({"model": cls.model.state_dict()}, cls.tmp / "best.pt")
        cls.site = cls.tmp / "site"
        cls.site.mkdir()
        settings = {"model": {"width": 48, "layers": 2, "attention_heads": 4, "context_pieces": cls.context}}
        cls.numbers = export_site.export_numbers(cls.tmp / "best.pt", settings, cls.site)
        (cls.site / "word-pieces.json").write_text(json.dumps(cls.data), encoding="utf-8")
        cls.topic_words = topic.build_word_list()
        (cls.site / "topic-words.json").write_text(json.dumps({"words": cls.topic_words}), encoding="utf-8")
        shutil.copyfile(PROJECT / "page" / "ukaml.js", cls.site / "ukaml.js")
        topics = [{"name": n, "line": l, "questions": q} for n, l, q in chat.TOPICS]
        (cls.site / "index.html").write_text(export_site.site_page(chat.PAGE.read_text(encoding="utf-8"), topics),
                                             encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_refuses_before_final_test(self):
        with self.assertRaises(SystemExit) as e:
            export_site.main(["--final-record", str(self.tmp / "no-such-record.json"), "--out", str(self.tmp / "x")])
        self.assertIn("UK-WEB-01", str(e.exception))
        self.assertFalse((self.tmp / "x").exists())

    def test_numbers_unchanged_and_shared_table_once(self):
        manifest = json.loads((self.site / "model.json").read_text(encoding="utf-8"))
        expected = sum(p.numel() for p in self.model.parameters())     # the shared table counts once
        self.assertEqual(self.numbers, expected)
        self.assertEqual((self.site / "model.bin").stat().st_size, 4 * expected)
        self.assertNotIn("to_scores.weight", [t[0] for t in manifest["tensors"]])

    def test_page_changes_and_credit(self):
        html = (self.site / "index.html").read_text(encoding="utf-8")
        self.assertNotIn('fetch("/ask"', html)
        self.assertIn('<script src="ukaml.js"></script>', html)
        self.assertIn("Open Government", html)
        self.assertIn("UK AML is a practice model. Its answers can be wrong. Do not rely on them.", html)
        self.assertIn("Politically exposed persons", html)
        with self.assertRaises(SystemExit):
            export_site.site_page("<html>changed page</html>", [])

    @unittest.skipUnless(node_ok(), "Node.js is not installed")
    def test_javascript_gives_the_same_answers_as_pytorch(self):
        questions = check_questions(25) + ["What is the weather today?", "PEP?", "x" * 150]
        expected = [answering.answer(self.model, self.wp, q) for q in questions]
        script = """
const fs=require("fs"); const U=require(process.argv[1]); const d=process.argv[2];
const b=fs.readFileSync(d+"/model.bin"); const buf=b.buffer.slice(b.byteOffset,b.byteOffset+b.length);
const uk=U.fromFiles(JSON.parse(fs.readFileSync(d+"/model.json")),buf,JSON.parse(fs.readFileSync(d+"/word-pieces.json")),
                     JSON.parse(fs.readFileSync(d+"/topic-words.json")));
const qs=JSON.parse(fs.readFileSync(0,"utf8"));
console.log(JSON.stringify({answers:qs.map(q=>U.answer(uk.model,uk.wp,q)), pieces:qs.map(q=>uk.wp.encode(q)),
  replies:qs.map(q=>uk.ask(q))}));"""
        run = subprocess.run(["node", "-e", script, str(self.site / "ukaml.js"), str(self.site)],
                             input=json.dumps(questions), capture_output=True, encoding="utf-8", timeout=300)
        self.assertEqual(run.returncode, 0, run.stderr)
        got = json.loads(run.stdout)
        self.assertEqual(got["pieces"], [self.wp.encode(q) for q in questions])
        self.assertEqual(got["answers"], expected)
        check = topic.TopicCheck(self.topic_words, self.wp)
        for q, r in zip(questions, got["replies"]):
            message, why = check.first_reply(q)
            self.assertEqual(r["kind"], "model" if message is None else why)
            if message:
                self.assertEqual(r["reply"], message)

    def test_reads_laptop_files_with_a_byte_order_mark(self):
        (self.tmp / "runs" / "round-2").mkdir(parents=True, exist_ok=True)
        (self.tmp / "runs" / "final").mkdir(parents=True, exist_ok=True)
        (self.tmp / "runs" / "round-2" / "check-results.csv").write_text(
            "base_pair,question,model_answer\nCDD-01,Q one?,A one.\nscore: 1 of 1\n", encoding="utf-8-sig")
        (self.tmp / "runs" / "final" / "final-answers.csv").write_text(
            "final_no,question,model_answer\nF01,Q two?,A two.\n", encoding="utf-8-sig")
        old = same_answers.RESULTS_FOLDER
        same_answers.RESULTS_FOLDER = self.tmp / "runs"
        try:
            rows = same_answers.laptop_answers(2)
        finally:
            same_answers.RESULTS_FOLDER = old
        self.assertEqual([(r["id"], r["expected"]) for r in rows], [("CDD-01", "A one."), ("F01", "A two.")])

    def test_off_topic_questions_get_the_fixed_reply_on_the_laptop(self):
        real = topic.TopicCheck(json.loads((PROJECT / "topic-words.json").read_text(encoding="utf-8"))["words"], self.wp)
        for row in same_answers.off_topic_rows():
            self.assertEqual(real.first_reply(row["question"])[0], row["expected"])

    @unittest.skipUnless(node_ok(), "Node.js is not installed")
    def test_erf_matches_python(self):
        import math
        xs = [-7, -3.2, -2.5, -1, -0.3, 0, 1e-4, 0.7, 2.49, 2.51, 4, 9]
        run = subprocess.run(["node", "-e", f"const U=require(process.argv[1]);console.log(JSON.stringify({xs}.map(U.erf)))",
                              str(self.site / "ukaml.js")], capture_output=True, encoding="utf-8", timeout=60)
        for x, y in zip(xs, json.loads(run.stdout)):
            self.assertAlmostEqual(y, math.erf(x), places=12)

    @unittest.skipUnless(node_ok("playwright"), "Playwright is not installed")
    def test_same_answer_check_in_a_real_browser(self):
        questions = check_questions(6)
        rows = [{"set": "check", "id": f"C{i}", "question": q, "expected": answering.answer(self.model, self.wp, q)}
                for i, q in enumerate(questions)]
        rows[0]["expected"] = "a deliberately wrong answer"
        rows += same_answers.off_topic_rows()[:2]
        rows_file = self.tmp / "rows.json"
        rows_file.write_text(json.dumps(rows), encoding="utf-8")
        out = self.tmp / "site-check"
        proc = subprocess.Popen([sys.executable, str(PROJECT / "same_answers.py"), "--site", str(self.site),
                                 "--out", str(out), "--port", "0", "--no-browser", "--rows", str(rows_file)],
                                cwd=PROJECT, stdout=subprocess.PIPE, text=True)
        url = proc.stdout.readline().strip().split(": ", 1)[1]
        browse = ("const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();"
                  "const p=await b.newPage();await p.goto(process.argv[1]);"
                  "await p.waitForFunction(()=>document.getElementById('s').textContent.startsWith('Done'),null,{timeout:120000});"
                  "await b.close();})().catch(e=>{console.error(e);process.exit(1)})")
        subprocess.run(["node", "-e", browse, url], check=True, timeout=180)
        proc.wait(timeout=60)
        self.assertEqual(proc.returncode, 1)          # one answer was made wrong on purpose
        result = json.loads((out / "same-answers.json").read_text(encoding="utf-8"))
        self.assertEqual((result["same"], result["total"]), (7, 8))
        self.assertIn("NOT PASSED", (out / "same-answers.md").read_text(encoding="utf-8"))
        self.assertFalse((self.site / "check.html").exists())

    @unittest.skipUnless(node_ok("playwright"), "Playwright is not installed")
    def test_page_answers_in_the_browser(self):
        from functools import partial
        from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

        class Quiet(SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(self.site)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        q = check_questions(1)[0]
        try:
            browse = ("const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();"
                      "const p=await b.newPage();const req=[];p.on('request',r=>req.push(r.method()));"
                      "await p.goto(process.argv[1]);await p.fill('#q',process.argv[2]);await p.click('#ask');"
                      "await p.waitForSelector('.bot:not(.wait)');"
                      "const off=process.argv[3];await p.fill('#q',off);await p.click('#ask');"
                      "await p.waitForFunction(()=>document.querySelectorAll('.bot:not(.wait)').length==2);"
                      "const r=await p.$$eval('.bot',e=>e.map(x=>[x.className,x.textContent]));"
                      "console.log(JSON.stringify({r,post:req.includes('POST')}));await b.close();})()"
                      ".catch(e=>{console.error(e);process.exit(1)})")
            run = subprocess.run(["node", "-e", browse, f"http://127.0.0.1:{server.server_port}/", q,
                                  "Who won the football?"], capture_output=True, encoding="utf-8", timeout=180)
        finally:
            server.shutdown()
        self.assertEqual(run.returncode, 0, run.stderr)
        got = json.loads(run.stdout)
        self.assertEqual(got["r"][0], ["bot", answering.answer(self.model, self.wp, q)])
        self.assertEqual(got["r"][1], ["bot off", topic.FIXED_REPLY])
        self.assertFalse(got["post"])                 # nothing is sent anywhere


if __name__ == "__main__":
    unittest.main()
