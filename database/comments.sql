CREATE TABLE IF NOT EXISTS comments (
  id TEXT PRIMARY KEY,
  slug TEXT NOT NULL,
  page_path TEXT NOT NULL,
  language TEXT NOT NULL CHECK (language IN ('nl', 'en')),
  name TEXT NOT NULL,
  email TEXT,
  notify INTEGER NOT NULL DEFAULT 0,
  body TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved')),
  reply TEXT,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
  replied_at TEXT,
  notified_at TEXT
);
CREATE INDEX IF NOT EXISTS comments_visible ON comments (slug, status, created_at);
