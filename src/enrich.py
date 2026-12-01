"""Enrich titles with AniList metadata (free, no API key).
python src/enrich.py          # only titles not enriched yet
python src/enrich.py --all    # redo everything
"""
import sys
import time
from difflib import SequenceMatcher

import requests
from db import get_conn, init_db

URL = "https://graphql.anilist.co"
QUERY = """
query ($search: String) {
  Page(perPage: 8) {
    media(search: $search, type: MANGA, sort: SEARCH_MATCH) {
      id
      title { romaji english }
      genres
      status
      chapters
      averageScore
      countryOfOrigin
      coverImage { large }
    }
  }
}
"""


def search(title):
    for _ in range(3):
        r = requests.post(URL, json={"query": QUERY, "variables": {"search": title}}, timeout=15)
        if r.status_code == 429:  # rate limited, wait and retry
            time.sleep(int(r.headers.get("Retry-After", 30)))
            continue
        r.raise_for_status()
        return r.json()["data"]["Page"]["media"]
    return []


def similarity(title, m):
    names = [n for n in m["title"].values() if n]
    return max(SequenceMatcher(None, title.lower(), n.lower()).ratio() for n in names)


def best_match(title):
    results = search(title)
    if not results:
        return None
    # webtoons are mostly Korean/Chinese, so nudge those up
    def rank(m):
        return similarity(title, m) + (0.1 if m["countryOfOrigin"] in ("KR", "CN") else 0)
    m = max(results, key=rank)
    return m if similarity(title, m) >= 0.6 else None


def enrich(redo=False):
    init_db()
    sql = "SELECT id, title FROM titles"
    if not redo:
        sql += " WHERE external_id IS NULL"
    ok, missed = 0, []
    with get_conn() as conn:
        for row in conn.execute(sql).fetchall():
            m = best_match(row["title"])
            time.sleep(0.7)  # stay under AniList's 90 req/min limit
            if not m:
                missed.append(row["title"])
                print(f"  ✗ {row['title']}")
                continue
            ongoing = 0 if m["status"] in ("FINISHED", "CANCELLED") else 1
            score = m["averageScore"] / 10 if m["averageScore"] else None
            conn.execute(
                """UPDATE titles SET external_id=?, genres=?, cover_url=?, is_ongoing=?,
                   avg_rating=?, total_chapters=COALESCE(total_chapters, ?)
                   WHERE id=?""",
                (str(m["id"]), ", ".join(m["genres"]), m["coverImage"]["large"],
                 ongoing, score, m["chapters"], row["id"]),
            )
            ok += 1
            print(f"  ✓ {row['title']} -> {m['title']['romaji']}")
    print(f"\nEnriched {ok} | No match {len(missed)}")
    if missed:
        print("Unmatched (fix spelling in the app, then re-run):", ", ".join(missed))


if __name__ == "__main__":
    enrich(redo="--all" in sys.argv)