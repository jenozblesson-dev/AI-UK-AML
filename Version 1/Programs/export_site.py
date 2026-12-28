"""Story 12, part 1: make the files for the free web page (UK-WEB-01, UK-WEB-02).

Run it from the project folder with:   python export_site.py --round 2

What it does, in plain words:
1. Refuses if the final test has not been run (UK-WEB-01): nothing is made
   for the web before the final test is recorded.
2. Reads the round's best.pt and writes its learned numbers, unchanged, to
   site/model.bin (about 21 MB), with site/model.json saying where each
   table of numbers starts.
3. Copies the word-piece list and the topic words.
4. Writes site/index.html: the same page as the laptop's chat page, but the
   answers come from page/ukaml.js inside the browser instead of chat.py.

The site folder is only made here, on this computer. It is not put online:
that is a separate step after approval. The folder is not committed to
the private repository (it is in .gitignore).
"""
import argparse
from array import array
import json
import shutil
import sys
from pathlib import Path

from places import RESULTS_FOLDER

PROJECT = Path(__file__).resolve().parent
SITE = PROJECT / "site"
FINAL_RECORD = RESULTS_FOLDER / "final" / "final-run-record.json"

CREDIT = ("<p class=\"note\">Built from documents on legislation.gov.uk and GOV.UK (HMRC), used under the "
          "<a style=\"color:inherit\" href=\"https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/\">Open Government "
          "Licence v3.0</a>. The model runs in your browser: your questions are not sent anywhere.</p>")
LOADING = "Loading the model (about 21 MB) the first time…"


def export_numbers(model_file, settings, out):
    import torch
    saved = torch.load(model_file, map_location="cpu", weights_only=False)
    state = saved["model"]
    m = settings["model"]
    tensors, offset = [], 0
    with open(out / "model.bin", "wb") as f:
        for name, value in state.items():
            if name == "to_scores.weight":        # the same table as piece_rows.weight
                continue
            numbers = array("f", value.detach().to(torch.float32).flatten().tolist())
            if sys.byteorder != "little":
                numbers.byteswap()
            f.write(numbers.tobytes())
            tensors.append([name, offset, len(numbers)])
            offset += len(numbers)
    shape = {"pieces": int(state["piece_rows.weight"].shape[0]), "width": m["width"], "layers": m["layers"],
             "heads": m["attention_heads"], "context": m["context_pieces"]}
    (out / "model.json").write_text(json.dumps({"about": f"Learned numbers of {model_file.parent.name}, "
                                                "written unchanged by export_site.py.",
                                                "shape": shape, "numbers": offset, "tensors": tensors}, indent=0),
                                    encoding="utf-8")
    return offset


def site_page(page_html, topics):
    """The laptop page, with the answers coming from ukaml.js. Every change is checked to have happened."""
    changes = [
        ("/*TOPICS*/[]", json.dumps(topics)),
        ('const r = await fetch("/ask", {method:"POST", headers:{"Content-Type":"application/json"}, '
         'body:JSON.stringify({question:text})});\n    const data = await r.json();',
         "const data = await ready.then(uk => new Promise(done => setTimeout(() => done(uk.ask(text)), 20)));"),
        ("The model is not answering. Check that chat.py is still running in the command window, then ask again.",
         "The model could not be loaded. Check the internet connection, reload the page and ask again."),
        ('const wait = add("bot wait", "Writing an answer…");',
         'const wait = add("bot wait", loaded ? "Writing an answer…" : "' + LOADING + '");'),
        ("<script>\nconst TOPICS",
         '<script src="ukaml.js"></script>\n<script>\nlet loaded = false;\n'
         'const ready = UKAML.loadFrom("./").then(uk => { loaded = true; return uk; });\nconst TOPICS'),
        ("Always check the official guidance.</p>", "Always check the official guidance.</p>\n  " + CREDIT),
    ]
    for old, new in changes:
        if page_html.count(old) != 1:
            raise SystemExit(f"page/index.html has changed, so the web page cannot be made. Not found once: {old[:60]}")
        page_html = page_html.replace(old, new)
    return page_html


def main(argv=None):
    from chat import PAGE, TOPICS
    from settings import load_settings
    from word_pieces import LIST_FILE
    from topic import WORDS_FILE
    parser = argparse.ArgumentParser(description="Make the files for the UK AML web page")
    parser.add_argument("--round", type=int, default=2)
    parser.add_argument("--out", default=str(SITE))
    parser.add_argument("--final-record", default=str(FINAL_RECORD))
    args = parser.parse_args(argv)
    if not Path(args.final_record).exists():
        raise SystemExit("Refused (UK-WEB-01): the final test is not recorded yet, so nothing is made for the web.")
    model_file = RESULTS_FOLDER / f"round-{args.round}" / "best.pt"
    if not model_file.exists():
        raise SystemExit(f"Not found: {model_file}")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    numbers = export_numbers(model_file, load_settings(), out)
    shutil.copyfile(LIST_FILE, out / "word-pieces.json")
    shutil.copyfile(WORDS_FILE, out / "topic-words.json")
    shutil.copyfile(PROJECT / "page" / "ukaml.js", out / "ukaml.js")
    topics = [{"name": n, "line": l, "questions": q} for n, l, q in TOPICS]
    (out / "index.html").write_text(site_page(PAGE.read_text(encoding="utf-8"), topics), encoding="utf-8")
    size = (out / "model.bin").stat().st_size
    print(f"Wrote {numbers:,} learned numbers ({size / 1e6:.1f} MB) and the page to {out}")
    print("Nothing is online. Open it with:  python -m http.server 8041 --directory site   then http://127.0.0.1:8041")
    return 0


if __name__ == "__main__":
    sys.exit(main())
