"""Story 2: download the documents listed in sources.json (UK-DAT-01, 02, 03, 06).

Run it from the project folder with:   python download.py

What it does, in plain words:
1. Reads sources.json. Nothing outside that list is ever fetched (UK-DAT-01).
2. Fetches each document politely: it names itself, waits at least 1 second
   between requests, and when a site answers "being prepared" (HTTP 202) or
   does not answer, waits 30 seconds and asks again, up to 10 times (UK-DAT-02).
3. Saves every file exactly as it arrived in Source documents/raw/<source id>/, and writes
   one line per file in Source documents/download-log.csv with the date and address (UK-DAT-03).
4. Writes CREDITS.md, naming every source and the licence line (UK-DAT-06).
5. If a source still fails after 10 tries, it stops and names the source.
   The exception is a source marked "retry_later" in sources.json (the
   Proceeds of Crime Act, decision of 27 Dec): it is noted in the log
   as not downloaded, the other sources carry on, and it is tried again on
   the next run.
6. A source that is already downloaded is not fetched again, so a later run
   only asks for what is still missing.

Only Python's own tools are used here; no extra toolkit is needed.
"""
import csv
import datetime
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from places import DOCUMENTS_FOLDER

PROJECT = Path(__file__).resolve().parent
SOURCES = PROJECT / "sources.json"
RAW = DOCUMENTS_FOLDER / "raw"
LOG = DOCUMENTS_FOLDER / "download-log.csv"
CREDITS = DOCUMENTS_FOLDER / "CREDITS.md"

NAME = "uk-aml-learning-project/1.0 (personal learning project; polite one-off download)"
PAUSE_SECONDS = 1.2        # at least 1 second between requests
WAIT_SECONDS = 30          # wait when a page is "being prepared"
MOST_TRIES = 10


class DownloadFailed(Exception):
    """Raised when a source still fails after the last try."""


class Fetcher:
    """Fetches one address at a time, politely, and counts the waits.

    The tests give it a pretend 'opener' and 'sleep' so that no real
    internet or real waiting is needed to check it.
    """

    def __init__(self, opener=None, sleep=time.sleep, say=print):
        self.opener = opener or self._real_open
        self.sleep = sleep
        self.say = say
        self.first = True

    @staticmethod
    def _real_open(url):
        request = urllib.request.Request(url, headers={"User-Agent": NAME})
        with urllib.request.urlopen(request, timeout=180) as answer:
            return answer.status, answer.read()

    def get(self, url, source_id):
        """Return (bytes, number of waits). Raise DownloadFailed after 10 tries."""
        waits = 0
        for attempt in range(1, MOST_TRIES + 1):
            if not self.first:
                self.sleep(PAUSE_SECONDS)
            self.first = False
            try:
                status, body = self.opener(url)
            except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
                status, body = None, str(error)
            if status == 200 and body:
                return body, waits
            reason = "being prepared" if status == 202 else f"no usable answer ({status})"
            if attempt < MOST_TRIES:
                waits += 1
                self.say(f"  {source_id}: {reason}, waiting {WAIT_SECONDS} s (try {attempt} of {MOST_TRIES})")
                self.sleep(WAIT_SECONDS)
        raise DownloadFailed(
            f"Source {source_id} still failed after {MOST_TRIES} tries: {url}. Nothing more was downloaded."
        )


def safe_name(text):
    """Turn an address or title into a short, safe file name, keeping its ending (such as .pdf)."""
    clean = re.sub(r"[^A-Za-z0-9._-]+", "-", text).strip("-") or "file"
    stem, dot, ending = clean.rpartition(".")
    if not dot or len(ending) > 5:
        return clean[:80]
    return stem[:75] + "." + ending


def files_of(source, fetcher):
    """Yield (file name, address, bytes, waits) for every file of one source."""
    sid, kind, url = source["id"], source["kind"], source["url"]
    if kind == "page":
        body, waits = fetcher.get(url, sid)
        yield "page.htm", url, body, waits
    elif kind == "gov_uk_manual":
        # The manual's front page (as data) lists its sections by part.
        body, waits = fetcher.get(url, sid)
        yield "manual.json", url, body, waits
        manual = json.loads(body)
        for group in manual["details"]["child_section_groups"]:
            if not any(group.get("title", "").startswith(p) for p in source["parts"]):
                continue
            for section in group["child_sections"]:
                page_url = "https://www.gov.uk/api/content" + section["base_path"]
                page, waits = fetcher.get(page_url, sid)
                yield section["section_id"].lower() + ".json", page_url, page, waits
    elif kind == "gov_uk_publication":
        # The publication page (as data) lists its attachments: a PDF or an HTML page.
        body, waits = fetcher.get(url, sid)
        yield "publication.json", url, body, waits
        publication = json.loads(body)
        for item in publication["details"].get("attachments", []):
            link = item.get("url", "")
            if link.startswith("https://assets.publishing.service.gov.uk/"):
                data, waits = fetcher.get(link, sid)
                yield safe_name(link.rsplit("/", 1)[-1]), link, data, waits
            elif link.startswith("/government/"):
                page_url = "https://www.gov.uk/api/content" + link
                data, waits = fetcher.get(page_url, sid)
                yield safe_name(link.rsplit("/", 1)[-1]) + ".json", page_url, data, waits
    else:
        raise ValueError(f"Unknown kind '{kind}' for source {sid} in sources.json")


def write_credits(settings, when):
    """Write CREDITS.md: every source with title, publisher, address, date, and the licence line once."""
    lines = [
        "# Credits",
        "",
        settings["credit_line"],
        "",
        "UK AML is a personal learning project. It is not endorsed by the UK government or any of the publishers below.",
        "Some legislation text comes from EU law, which legislation.gov.uk also makes free to reuse.",
        "",
        "| Source | Title | Publisher | Address | Downloaded | Used for |",
        "|---|---|---|---|---|---|",
    ]
    for s in settings["sources"]:
        lines.append(f"| {s['id']} | {s['name']} | {s['publisher']} | {s['address']} | {when} | {s['role']} |")
    lines += ["", "The model's design was guided by nanoGPT by Andrej Karpathy (MIT licence), read as a teaching example (C24). The UK AML code is written fresh.", ""]
    CREDITS.write_text("\n".join(lines), encoding="utf-8")


def main(fetcher=None, only=None):
    settings = json.loads(SOURCES.read_text(encoding="utf-8"))
    fetcher = fetcher or Fetcher()
    today = datetime.date.today().isoformat()
    LOG.parent.mkdir(parents=True, exist_ok=True)
    new_log = not LOG.exists()
    missing = []
    with open(LOG, "a", newline="", encoding="utf-8") as log_file:
        log = csv.writer(log_file)
        if new_log:
            log.writerow(["source", "file", "address", "downloaded_at", "bytes", "waits"])
        for source in settings["sources"]:
            if only and source["id"] not in only:
                continue
            folder = RAW / source["id"]
            if folder.is_dir() and any(folder.iterdir()):
                print(f"{source['id']}: already downloaded, not fetched again")
                continue
            print(f"{source['id']}: {source['name']}")
            folder.mkdir(parents=True, exist_ok=True)
            try:
                for name, address, data, waits in files_of(source, fetcher):
                    (folder / name).write_bytes(data)       # saved exactly as it arrived
                    stamp = datetime.datetime.now().isoformat(timespec="seconds")
                    log.writerow([source["id"], f"{source['id']}/{name}", address, stamp, len(data), waits])
                    log_file.flush()
                    print(f"  saved {name} ({len(data):,} bytes, {waits} waits)")
            except DownloadFailed as error:
                print(str(error))
                for leftover in folder.iterdir():      # never keep half a source
                    leftover.unlink()
                if source.get("retry_later"):
                    stamp = datetime.datetime.now().isoformat(timespec="seconds")
                    log.writerow([source["id"], "(not downloaded, tried again next run)", source["url"], stamp, 0, MOST_TRIES - 1])
                    missing.append(source["id"])
                    continue
                return 1
    write_credits(settings, today)
    if missing:
        print(f"Not downloaded this time, tried again next run: {', '.join(missing)}.")
    print("Done. Files are in Source documents/raw, the log is Source documents/download-log.csv, and CREDITS.md is written.")
    return 0


if __name__ == "__main__":
    sys.exit(main(only=sys.argv[1:] or None))
