"""Bulk import: one title per line.
Format:  Title | status | last_chapter   (status + chapter optional)
Status:  reading, completed, dropped, hold, plan
Example: Lookism | dropped | 120
"""
import sys
from pathlib import Path
from string import capwords
from db import get_conn, init_db

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FILE = ROOT / "data" / "raw" / "titles.txt"

STATUS = {
    "reading": "reading", "r": "reading",
    "completed": "completed", "c": "completed", "done": "completed",
    "dropped": "dropped", "d": "dropped",
    "hold": "on_hold", "on_hold": "on_hold", "h": "on_hold",
    "plan": "plan_to_read", "p": "plan_to_read",
}

def parse_line(line):
    parts = [p.strip() for p in line.split("|")]
    title = " ".join(parts[0].split())
    if not title:
        return None
    status = STATUS.get(parts[1].lower(), "reading") if len(parts) > 1 else "reading"
    chapter = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
    return capwords(title) if title.islower() else title, status, chapter

def import_file(path=DEFAULT_FILE):
    init_db()
    added = skipped = 0
    with get_conn() as conn:
        for raw in Path(path).read_text().splitlines():
            if not raw.strip() or raw.startswith("#"):
                continue
            row = parse_line(raw)
            if not row:
                continue
            title, status, chapter = row
            cur = conn.execute(
                "INSERT OR IGNORE INTO titles (title, status, last_chapter) VALUES (?,?,?)",
                (title, status, chapter),
            )
            if cur.rowcount:
                added += 1
                if chapter:
                    conn.execute(
                        "INSERT INTO progress_log (title_id, chapter) VALUES (?,?)",
                        (cur.lastrowid, chapter),
                    )
            else:
                skipped += 1
    print(f"Added {added} | Skipped duplicates {skipped}")

if __name__ == "__main__":
    import_file(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_FILE)