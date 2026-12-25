#!/usr/bin/env python3
"""Reads my GitHub contribution graph and shows the rose card for the matching mood. Standard library only.

    python3 rose/mood.py --user e-yang6      # read the graph and redraw
    python3 rose/mood.py --mood thrilled     # or pick one

  napping      no contributions for 4+ days
  daydreaming  none for 2-3 days
  curious      a light day (below my median)
  focused      a normal day (at least my median for the year)
  thrilled     a day in my top 10%

The five moods and these rules follow Mochi by Soham Daga (MIT): https://github.com/sohamd22/mochi-github
"""
import argparse
import json
import os
import re
import shutil
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
MOODS = ("napping", "daydreaming", "curious", "focused", "thrilled")


def get(url, body=None, **headers):
    req = urllib.request.Request(url, data=body, headers={"User-Agent": "rose-card", **headers})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode()


def from_api(user, token):
    q = ("query($u:String!){user(login:$u){contributionsCollection{contributionCalendar"
         "{weeks{contributionDays{date contributionCount}}}}}}")
    data = json.loads(get("https://api.github.com/graphql",
                          json.dumps({"query": q, "variables": {"u": user}}).encode(),
                          Authorization="bearer " + token, **{"Content-Type": "application/json"}))
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return {d["date"]: d["contributionCount"] for w in weeks for d in w["contributionDays"]}


def from_page(user):
    page = get(f"https://github.com/users/{user}/contributions")
    ids = {i: d for d, i in re.findall(r'data-date="(\d{4}-\d\d-\d\d)" id="(contribution-day-component-[\d-]+)"', page)}
    days = {}
    for i, txt in re.findall(r'<tool-tip[^>]*for="(contribution-day-component-[\d-]+)"[^>]*>([^<]*)</tool-tip>', page):
        if i in ids:
            m = re.match(r"\s*(\d[\d,]*)", txt)
            days[ids[i]] = int(m.group(1).replace(",", "")) if m else 0
    return days


def load(user):
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        try:
            return from_api(user, token)
        except Exception as e:  # fall back to the public page
            print(f"API failed ({e}); reading the public contributions page", file=sys.stderr)
    return from_page(user)


def mood_for(days):
    if not days:
        return "napping"
    counts = [days[d] for d in sorted(days)][::-1]           # most recent day first
    gap = next((i for i, c in enumerate(counts) if c), len(counts))
    if gap >= 4:
        return "napping"
    if gap >= 2:
        return "daydreaming"
    active = sorted(c for c in counts if c)
    pct = lambda p: active[min(len(active) - 1, int(len(active) * p))]
    latest = counts[gap]
    if latest >= max(pct(0.9), 2):
        return "thrilled"
    return "focused" if latest >= pct(0.5) else "curious"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--user", default=os.environ.get("GITHUB_REPOSITORY_OWNER"))
    p.add_argument("--mood", choices=MOODS)
    a = p.parse_args()
    if not (a.mood or a.user):
        p.error("say whose graph to read: --user you")
    mood = a.mood or mood_for(load(a.user))
    for theme in ("light", "dark"):     # the cards are pre-rendered by src/model.py + src/card.py
        shutil.copyfile(os.path.join(HERE, "cards", f"{mood}-{theme}.svg"), os.path.join(HERE, f"now-{theme}.svg"))
    print(f"mood: {mood}")


if __name__ == "__main__":
    main()
