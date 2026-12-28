"""Story 8: the UK AML chat page on the laptop (UK-PAG-01 to 04, UK-ANS-01, 03, 04).

Run it from the project folder with:   python chat.py   [--round N]
Then open http://127.0.0.1:8040 in the browser. It works with the Wi-Fi off:
the page, its fonts and the model are all on the laptop.

What it does, in plain words:
1. Loads the best model of the round once, when it starts.
2. Shows page/index.html: the name, the warning line, eight topic cards with
   example questions, the questions and answers so far and the question box.
3. For each question: the topic check first (empty, too long, unknown
   characters, off topic each get a fixed reply), and only then the model.
It uses only Python's own small web server, so nothing else is installed.
Port 8040 is used because 8000 to 8010 and 8020 belong to other tools.
"""
import argparse
import csv
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock

from places import RESULTS_FOLDER

PROJECT = Path(__file__).resolve().parent
PAGE = PROJECT / "page" / "index.html"
PORT = 8040

# The eight topics on the start page (layout option 2).
# Every example question comes from the practice set, never from the check or final questions.
TOPICS = [
    ("Customer due diligence", "Checking who a customer is and why they want the service.",
     ["What is customer due diligence?", "When must a firm apply customer due diligence?",
      "What are the main customer due diligence measures?"]),
    ("Enhanced due diligence", "Extra checks when the risk is higher.",
     ["What is enhanced due diligence?", "When must a firm apply enhanced due diligence?",
      "What is a FATF call for action country?"]),
    ("Politically exposed persons", "People with prominent public jobs, and their family.",
     ["What is a politically exposed person?", "Who counts as holding a prominent public function?",
      "Why may a PEP present a higher risk?"]),
    ("Risk assessment", "How a firm works out where its money laundering risks are.",
     ["What is a firm's money laundering risk assessment?", "Why does a firm need a risk assessment?",
      "Does a risk assessment have to be in writing?"]),
    ("Ongoing monitoring", "Keeping an eye on customers after they are taken on.",
     ["What is ongoing monitoring?", "Is ongoing monitoring a legal requirement?",
      "Why must a firm keep its customer records up to date?"]),
    ("Suspicious activity reports", "Reporting a suspicion of money laundering.",
     ["What is suspicious activity reporting?", "Who receives suspicious activity reports in the UK?",
      "What is a nominated officer?"]),
    ("Record keeping", "Which records to keep, and for how long.",
     ["Why must a firm keep anti-money laundering records?", "What transaction records must a firm keep?",
      "How long must customer due diligence records be kept?"]),
    ("Training", "Who must be trained, and what it covers.",
     ["Who must receive anti-money laundering training?", "Who is a relevant employee?",
      "What should anti-money laundering training cover?"]),
]
EXAMPLES = [q for _, _, qs in TOPICS for q in qs]


def page_html():
    topics = [{"name": n, "line": l, "questions": q} for n, l, q in TOPICS]
    return PAGE.read_text(encoding="utf-8").replace("/*TOPICS*/[]", json.dumps(topics))


class Answerer:
    """The topic check, then the model. One question at a time."""

    def __init__(self, model, wp, topic, answer_fn):
        self.model, self.wp, self.topic, self.answer_fn = model, wp, topic, answer_fn
        self.lock = Lock()

    def reply(self, question):
        message, why = self.topic.first_reply(question)
        if message:
            return {"reply": message, "kind": why}
        with self.lock:
            return {"reply": self.answer_fn(self.model, self.wp, question.strip()), "kind": "model"}


def make_handler(answerer):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, code, body, kind):
            data = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                self._send(200, page_html(), "text/html; charset=utf-8")
            else:
                self._send(404, "Not found", "text/plain; charset=utf-8")

        def do_POST(self):
            if self.path != "/ask":
                return self._send(404, "Not found", "text/plain; charset=utf-8")
            try:
                length = min(int(self.headers.get("Content-Length", 0)), 10_000)
                question = str(json.loads(self.rfile.read(length) or b"{}").get("question", ""))
            except (ValueError, json.JSONDecodeError):
                question = ""
            started = time.monotonic()
            result = answerer.reply(question)
            result["seconds"] = round(time.monotonic() - started, 2)
            self._send(200, json.dumps(result), "application/json")

        def log_message(self, *args):      # keep the command window quiet: no questions are logged
            pass
    return Handler


def main():
    from answering import answer, load
    from settings import load_settings
    from topic import TopicCheck
    from word_pieces import LIST_FILE
    parser = argparse.ArgumentParser(description="UK AML chat page")
    parser.add_argument("--round", type=int, default=2)
    args = parser.parse_args()
    model, wp = load(RESULTS_FOLDER / f"round-{args.round}" / "best.pt", load_settings(), LIST_FILE)
    server = ThreadingHTTPServer(("127.0.0.1", PORT), make_handler(Answerer(model, wp, TopicCheck.load(wp), answer)))
    print(f"UK AML is ready: open http://127.0.0.1:{PORT} in the browser. Press Ctrl+C here to stop it.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
