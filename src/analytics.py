import pandas as pd
from db import get_conn

STATUSES = ["reading", "completed", "dropped", "on_hold", "plan_to_read"]


def load_titles():
    with get_conn() as c:
        return pd.read_sql("SELECT * FROM titles", c)


def load_log():
    with get_conn() as c:
        return pd.read_sql(
            "SELECT l.chapter, l.logged_at, t.title FROM progress_log l "
            "JOIN titles t ON t.id = l.title_id", c, parse_dates=["logged_at"])


def explode_genres(df):
    d = df.dropna(subset=["genres"]).copy()
    d["genre"] = d["genres"].str.split(",")
    d = d.explode("genre")
    d["genre"] = d["genre"].str.strip()
    return d[d["genre"] != ""]


def genre_summary(df):
    g = explode_genres(df)
    if g.empty:
        return pd.DataFrame()
    ct = pd.crosstab(g["genre"], g["status"])
    for s in STATUSES:
        if s not in ct:
            ct[s] = 0
    ct["total"] = ct[STATUSES].sum(axis=1)
    finished = ct["completed"] + ct["dropped"]
    ct["completion_rate"] = (ct["completed"] / finished.where(finished > 0) * 100).round(0)
    return ct.sort_values("total", ascending=False).reset_index()


def drop_points(df):
    return df[(df["status"] == "dropped") & (df["last_chapter"] > 0)]


def rating_gap(df):
    r = df.dropna(subset=["my_rating", "avg_rating"]).copy()
    r["gap"] = (r["my_rating"] - r["avg_rating"]).round(1)
    return r


def headlines(df):
    out = []
    gs = genre_summary(df)
    if not gs.empty:
        ok = gs[(gs["completed"] + gs["dropped"]) >= 2].dropna(subset=["completion_rate"])
        if not ok.empty:
            best = ok.sort_values("completion_rate", ascending=False).iloc[0]
            worst = ok.sort_values("completion_rate").iloc[0]
            out.append(f"Most finished genre: **{best.genre}** ({best.completion_rate:.0f}% completion)")
            out.append(f"Most abandoned genre: **{worst.genre}** ({worst.completion_rate:.0f}% completion)")
    dp = drop_points(df)
    if len(dp) >= 3:
        out.append(f"You typically drop a series around chapter **{int(dp.last_chapter.median())}**")
    rg = rating_gap(df)
    if len(rg) >= 3:
        d = rg.gap.mean()
        out.append(f"You rate **{abs(d):.1f} points {'above' if d > 0 else 'below'}** the public average")
    reading = df[df.status == "reading"]
    if len(reading):
        out.append(f"**{len(reading)}** titles in progress, **{int((df.status == 'plan_to_read').sum())}** in the backlog")
    return outpy