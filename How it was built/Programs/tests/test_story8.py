"""Tests for story 8: the chat page, with a pretend model (no training needed)."""
import csv
import json
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import chat
import topic
import word_pieces

QA = Path(__file__).resolve().parent.parent.parent / "Training questions"
LINE = "UK AML is a practice model. Its answers can be wrong. Do not rely on them."


class ChatPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        wp = word_pieces.WordPieces(word_pieces.build("What is a politically exposed person? weather today x" * 3, 80))
        check = topic.TopicCheck(["politically", "exposed", "person"], wp)
        cls.answerer = chat.Answerer("model", wp, check, lambda m, w, q: "A PEP is a person with a prominent public function.")
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), chat.make_handler(cls.answerer))
        cls.url = f"http://127.0.0.1:{cls.server.server_port}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def ask(self, question):
        req = urllib.request.Request(self.url + "/ask", data=json.dumps({"question": question}).encode(),
                                     headers={"Content-Type": "application/json"})
        return json.loads(urllib.request.urlopen(req).read())

    def test_page_has_only_the_allowed_parts(self):
        html = urllib.request.urlopen(self.url + "/").read().decode()
        self.assertIn(LINE, html)
        self.assertIn(">UK AML<", html)
        self.assertIn(">Ask</button>", html)
        self.assertIn("Always check the official guidance.", html)
        self.assertIn("Politically exposed persons", html)
        page = chat.PAGE.read_text(encoding="utf-8").lower()        # the page without the topic list
        for word in ("loss", "score", "parameters", "training", "chart"):
            self.assertNotIn(word, page)
        self.assertNotIn("http://", html.replace("http://127.0.0.1", ""))   # nothing loaded from the internet
        self.assertNotIn("https://", html)

    def test_on_topic_goes_to_the_model(self):
        r = self.ask("What is a politically exposed person?")
        self.assertEqual(r["kind"], "model")
        self.assertLess(r["seconds"], 10)

    def test_off_topic_gets_the_fixed_reply(self):
        r = self.ask("What is the weather today?")
        self.assertEqual((r["reply"], r["kind"]), (topic.FIXED_REPLY, "off topic"))

    def test_empty_question(self):
        self.assertEqual(self.ask("   ")["reply"], "Please type a question.")

    def test_examples_come_from_practice_and_never_from_check(self):
        practice = {r["question"] for r in csv.DictReader(open(QA / "practice-set-v1.csv", encoding="utf-8"))}
        rows = list(csv.DictReader(open(QA / "practice-set-v1.csv", encoding="utf-8")))
        check = {r["question"] for r in csv.DictReader(open(QA / "check-set-v1.csv", encoding="utf-8"))}
        duties = {r["duty"] for r in rows if r["question"] in chat.EXAMPLES}
        self.assertEqual(len(chat.TOPICS), 8)
        self.assertEqual(len(duties), 8)                    # every duty has examples
        for name, line, questions in chat.TOPICS:
            self.assertTrue(2 <= len(questions) <= 3)
            self.assertEqual(len({r["duty"] for r in rows if r["question"] in questions}), 1)
        for q in chat.EXAMPLES:
            self.assertIn(q, practice)
            self.assertNotIn(q, check)
        self.assertFalse(any(p.name.lower().startswith("final") for p in QA.iterdir()))


if __name__ == "__main__":
    unittest.main()
