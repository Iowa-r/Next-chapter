import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import pandas as pd
import streamlit as st
from db import get_conn, init_db
from importer import parse_line

STATUSES = ["reading", "completed", "dropped", "on_hold", "plan_to_read"]
COLS = ["platform", "status", "last_chapter", "total_chapters", "my_rating", "notes"]

st.set_page_config(page_title="Next Chapter", page_icon="📚", layout="wide")
init_db()


def clean(v):
    if pd.isna(v):
        return None
    return v.item() if hasattr(v, "item") else v


def load():
    with get_conn() as c:
        return pd.read_sql(
            "SELECT id, title, platform, status, last_chapter, total_chapters, "
            "my_rating, notes FROM titles ORDER BY last_updated DESC", c)


def save_changes(old, new):
    old, new = old.set_index("id"), new.set_index("id")
    n = 0
    with get_conn() as c:
        for i, row in new.iterrows():
            prev = [clean(old.loc[i, k]) for k in COLS]
            vals = [clean(row[k]) for k in COLS]
            for j in (2, 3):  # chapters must be ints
                if vals[j] is not None:
                    vals[j] = int(vals[j])
            if vals == prev:
                continue
            c.execute(
                "UPDATE titles SET platform=?, status=?, last_chapter=?, total_chapters=?, "
                "my_rating=?, notes=?, last_updated=CURRENT_TIMESTAMP WHERE id=?",
                (*vals, int(i)))
            if vals[2] != prev[2] and vals[2]:
                c.execute("INSERT INTO progress_log (title_id, chapter) VALUES (?,?)",
                          (int(i), vals[2]))
            n += 1
    return n


def add_titles(text):
    added = 0
    with get_conn() as c:
        for line in text.splitlines():
            row = parse_line(line) if line.strip() else None
            if not row:
                continue
            cur = c.execute(
                "INSERT OR IGNORE INTO titles (title, status, last_chapter) VALUES (?,?,?)", row)
            added += cur.rowcount
    return added


st.title("📚 Next Chapter")
df = load()

# metrics
m = st.columns(5)
m[0].metric("Total", len(df))
for col, s in zip(m[1:], ["reading", "completed", "dropped", "on_hold"]):
    col.metric(s.replace("_", " ").title(), int((df.status == s).sum()))

# filters
with st.sidebar:
    st.header("Filter")
    picked = st.multiselect("Status", STATUSES, default=STATUSES)
    q = st.text_input("Search title")
view = df[df.status.isin(picked)]
if q:
    view = view[view.title.str.contains(q, case=False, na=False)]
view = view.reset_index(drop=True)

# editable table
st.caption("Edit status, chapter, rating or notes right in the table, then hit Save.")
edited = st.data_editor(
    view, hide_index=True, use_container_width=True, disabled=["id", "title"],
    column_config={
        "id": None,
        "status": st.column_config.SelectboxColumn("Status", options=STATUSES, required=True),
        "last_chapter": st.column_config.NumberColumn("Last ch.", min_value=0, step=1),
        "total_chapters": st.column_config.NumberColumn("Total ch.", min_value=0, step=1),
        "my_rating": st.column_config.NumberColumn("Rating", min_value=0, max_value=10, step=0.5),
    },
)
if st.button("💾 Save changes", type="primary"):
    st.success(f"Updated {save_changes(view, edited)} title(s)")
    st.rerun()

# add titles
with st.expander("➕ Add titles"):
    st.caption("One per line. Optional: `Title | status | chapter` (status: reading, completed, dropped, hold, plan)")
    text = st.text_area("Titles", height=150)
    if st.button("Add"):
        st.success(f"Added {add_titles(text)} new title(s)")
        st.rerun()