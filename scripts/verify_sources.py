"""Kiểm nguồn của events.json và legends.json: trang còn mở được và đúng người được dẫn.

python scripts/verify_sources.py  -> in từng URL không xác nhận được, thoát 1 nếu tên chuyên gia sai trang.
"""
import html
import json
import pathlib
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

DATA = pathlib.Path(__file__).resolve().parent.parent / "academy" / "app" / "data"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"


def fetch(url):
    run = subprocess.run(
        ["curl", "-sL", "--compressed", "-m", "40", "-A", UA, "-w", "\n__HTTP__%{http_code}", url],
        capture_output=True,
    )
    body, _, code = run.stdout.decode("utf-8", "replace").rpartition("\n__HTTP__")
    return code or "000", html.unescape(re.sub(r"<[^>]+>", " ", body))


def main():
    events = json.loads((DATA / "events.json").read_text(encoding="utf-8"))
    legends = json.loads((DATA / "legends.json").read_text(encoding="utf-8"))
    jobs = [
        (e["id"], u, "federal reserve" if "federalreserve.gov" in u else "gold")
        for e in events
        for u in e["sources"]
    ]
    jobs += [(e["id"], x["url"], x["name"]) for e in events for x in e["experts"]]
    jobs += [(x["id"], u, None) for x in legends for u in x["sources"]]
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda job: fetch(job[1]), jobs))
    wrong = 0
    for (owner, url, word), (code, text) in zip(jobs, results):
        plain = text.replace("’", "'").lower()
        found = word is None or word.lower() in plain
        if code == "200" and found:
            continue
        blocked = code in {"000", "401", "403", "429", "451", "503"} or len(plain) < 1500
        status = "CHẶN TRUY CẬP TỰ ĐỘNG" if blocked else "KHÔNG KHỚP"
        wrong += not blocked
        print(f"{status:24} {code} {owner}: {word or ''} {url}")
    print(f"Đã kiểm {len(jobs)} liên kết, {wrong} không khớp.")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
