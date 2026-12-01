CREATE TABLE IF NOT EXISTS titles (
  id             INTEGER PRIMARY KEY AUTOINCREMENT,
  title          TEXT NOT NULL UNIQUE,
  platform       TEXT,               -- Webtoon, Tapas, etc.
  status         TEXT NOT NULL DEFAULT 'plan_to_read'
                 CHECK (status IN ('reading','completed','dropped','on_hold','plan_to_read')),
  last_chapter   INTEGER DEFAULT 0,
  total_chapters INTEGER,
  is_ongoing     INTEGER,            -- 1 = ongoing, 0 = finished
  my_rating      REAL CHECK (my_rating BETWEEN 0 AND 10),
  avg_rating     REAL,
  genres         TEXT,               -- comma-separated
  cover_url      TEXT,
  external_id    TEXT,               -- API id for enrichment
  notes          TEXT,
  date_added     TEXT DEFAULT CURRENT_DATE,
  last_updated   TEXT DEFAULT CURRENT_TIMESTAMP
);

-- every progress update gets logged, which powers "reading over time" charts
CREATE TABLE IF NOT EXISTS progress_log (
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  title_id  INTEGER NOT NULL REFERENCES titles(id),
  chapter   INTEGER NOT NULL,
  logged_at TEXT DEFAULT CURRENT_TIMESTAMP
);