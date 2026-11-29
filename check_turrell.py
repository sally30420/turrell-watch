# 給 GitHub Actions 用：檢查一次所有場次，有位子就推播到 ntfy
import os
import time

import requests

SERIES_ID = "2004288042489"
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "")
H = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
API = "https://www.eventbrite.com/api/v3"


def future_event_ids():
    ids, cont = [], None
    while True:
        url = f"{API}/series/{SERIES_ID}/events/?time_filter=current_future"
        if cont:
            url += f"&continuation={cont}"
        r = requests.get(url, headers=H, timeout=20).json()
        ids += [e["id"] for e in r.get("events", [])]
        page = r.get("pagination", {})
        if not page.get("has_more_items"):
            return ids
        cont = page["continuation"]


def available_slots(ids):
    found = []
    for i in range(0, len(ids), 20):
        chunk = ",".join(ids[i:i + 20])
        r = requests.get(f"{API}/destination/events/?event_ids={chunk}"
                         f"&expand=ticket_availability&page_size=20", headers=H, timeout=20).json()
        for e in r.get("events", []):
            ta = e.get("ticket_availability") or {}
            if ta.get("has_available_tickets") and not ta.get("is_sold_out"):
                found.append((f'{e["start_date"]} {e["start_time"]}', e["url"]))
        time.sleep(1)
    return sorted(found)


ids = future_event_ids()
slots = available_slots(ids)
print(f"檢查了 {len(ids)} 個場次，有位子的：{len(slots)}")

for when, url in slots[:5]:            # 一次最多推播 5 則
    print(when, url)
    requests.post(f"https://ntfy.sh/{NTFY_TOPIC}", data=f"{when} 有位子！".encode(),
                  headers={"Title": "Turrell tickets!", "Click": url, "Priority": "high"},
                  timeout=10)
if len(slots) > 5:
    requests.post(f"https://ntfy.sh/{NTFY_TOPIC}", data=f"另外還有 {len(slots) - 5} 個場次有位子".encode(),
                  timeout=10)

name: Turrell ticket watch

on:
  schedule:
    - cron: "*/15 * * * *"
  workflow_dispatch:

jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install requests
      - run: python check_turrell.py
        env:
          NTFY_TOPIC: ${{ secrets.NTFY_TOPIC }}
