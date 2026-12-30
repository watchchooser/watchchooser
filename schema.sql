-- Community corrections (Cloudflare D1, database "watchchooser", binding DB).
-- Apply with:  npx wrangler d1 execute watchchooser --remote --file=schema.sql

CREATE TABLE IF NOT EXISTS submissions (
  id              INTEGER PRIMARY KEY AUTOINCREMENT,
  watch_id        TEXT NOT NULL,              -- the site's short id (sha1 of the watch URL, 12 hex)
  watch_url       TEXT,
  brand           TEXT,
  watch_name      TEXT,
  field           TEXT NOT NULL,              -- attribute key, e.g. "thick"
  current_value   TEXT,                       -- what the site showed when submitted (JSON, or "unknown" / "na")
  proposed_state  TEXT NOT NULL CHECK (proposed_state IN ('value', 'unknown', 'na')),
  proposed_value  TEXT,                       -- JSON, only for proposed_state = 'value'
  source_url      TEXT NOT NULL,
  notes           TEXT,
  attachment_key  TEXT,                       -- key in the UPLOADS KV namespace
  attachment_name TEXT,
  attachment_type TEXT,
  attachment_size INTEGER,
  email           TEXT,
  ip_hash         TEXT,                       -- salted hash, only for rate limiting
  status          TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
  final_state     TEXT,                       -- what the reviewer actually published (may be edited)
  final_value     TEXT,
  reviewer_note   TEXT,
  created_at      TEXT NOT NULL DEFAULT (datetime('now')),
  reviewed_at     TEXT
);
CREATE INDEX IF NOT EXISTS idx_sub_status ON submissions (status, created_at);
CREATE INDEX IF NOT EXISTS idx_sub_watch  ON submissions (watch_id, field);
CREATE INDEX IF NOT EXISTS idx_sub_ip     ON submissions (ip_hash, created_at);

-- Approved corrections, laid over the scraped data by the site (GET /api/overrides).
-- They survive rescrapes; delete a row to fall back to the scraped value.
CREATE TABLE IF NOT EXISTS overrides (
  watch_id      TEXT NOT NULL,
  field         TEXT NOT NULL,
  state         TEXT NOT NULL CHECK (state IN ('value', 'unknown', 'na')),
  value         TEXT,                         -- JSON
  source_url    TEXT,
  submission_id INTEGER REFERENCES submissions (id),
  updated_at    TEXT NOT NULL DEFAULT (datetime('now')),
  base_value    TEXT,                         -- JSON: the scraped value when the fix was made (/admin/ai); a later scrape that differs flags the fix for review
  PRIMARY KEY (watch_id, field)
);
-- Existing database: ALTER TABLE overrides ADD COLUMN base_value TEXT;   (done on 20 Dec 2026)

-- Admin decisions on suspect listings the build holds back (review.py; /admin -> "Listings to review").
-- published: shown on the site (record = the listing as it was held); removed: never shown again.
CREATE TABLE IF NOT EXISTS listing_reviews (
  watch_id   TEXT PRIMARY KEY,
  decision   TEXT NOT NULL CHECK (decision IN ('published', 'removed')),
  record     TEXT,
  brand      TEXT,
  name       TEXT,
  reason     TEXT,
  decided_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Watch news (lib/news.js). The news task proposes posts; the admin reviews them in /admin/news.html; published posts
-- are served at /blog/. Proposed posts move to the archive after 7 days without review; archived posts (expired,
-- rejected, pulled) are deleted 45 days after they were archived; published posts are kept until pulled.
CREATE TABLE IF NOT EXISTS news_posts (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  slug         TEXT NOT NULL UNIQUE,                 -- /blog/<slug>/; fixed once published
  title        TEXT NOT NULL,
  summary      TEXT NOT NULL DEFAULT '',
  body         TEXT NOT NULL,                        -- Markdown subset (renderMarkdown)
  sources      TEXT NOT NULL DEFAULT '[]',           -- JSON [{title, url}]
  review_notes TEXT NOT NULL DEFAULT '',             -- for the reviewer only, never shown on the site
  run_label    TEXT NOT NULL DEFAULT '',             -- which news run proposed it, e.g. "2026-12-13"
  article_at   TEXT,                                 -- when the original article was published; becomes the publish date
  status       TEXT NOT NULL DEFAULT 'proposed' CHECK (status IN ('proposed', 'published', 'expired', 'rejected', 'pulled')),
  drafted_at   TEXT NOT NULL DEFAULT (datetime('now')),
  published_at TEXT,                                 -- set when approved (approving again later sets a new date)
  updated_at   TEXT,                                 -- last edit after publishing ("Updated" on the post)
  status_at    TEXT NOT NULL DEFAULT (datetime('now')),  -- when it entered its status (starts the 45-day archive clock)
  reviewed_at  TEXT
);
CREATE INDEX IF NOT EXISTS idx_news_status ON news_posts (status, drafted_at);
CREATE INDEX IF NOT EXISTS idx_news_pub    ON news_posts (status, published_at);

-- Information pages edited in /admin/pages; a row replaces the built page's main content (lib/pages.js)
CREATE TABLE IF NOT EXISTS site_pages (
  path       TEXT PRIMARY KEY,                       -- "/about/"
  title      TEXT NOT NULL,                          -- the page heading
  body       TEXT NOT NULL,                          -- Markdown (renderMarkdown)
  updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Pictures the admin added for listings that have none (/admin/pictures). Shown on the site at once (GET /api/overrides ->
-- images) and baked into the next build (pictures.py). variant '' = the watch itself, else the colourway's slug.
CREATE TABLE IF NOT EXISTS image_links (
  watch_id    TEXT NOT NULL,
  variant     TEXT NOT NULL DEFAULT '',
  url         TEXT NOT NULL,                  -- the picture itself (https)
  source_url  TEXT,                           -- the page the admin pasted, if it was not the picture
  brand       TEXT,
  name        TEXT,
  variant_name TEXT,
  saved_at    TEXT NOT NULL DEFAULT (datetime('now')),
  PRIMARY KEY (watch_id, variant)
);

-- "Publish pictures" button (/admin/pictures): the time it was last pressed. pictures-sync.yml starts a deploy when the
-- live build (/pictures-built.txt) doesn't hold this time yet. One row.
CREATE TABLE IF NOT EXISTS pictures_publish (
  id           INTEGER PRIMARY KEY CHECK (id = 1),
  requested_at TEXT NOT NULL
);

-- Listings the admin chose to keep without a picture ("Publish as is" in /admin/pictures); they leave the to-do list.
CREATE TABLE IF NOT EXISTS picture_asis (
  watch_id TEXT NOT NULL, variant TEXT NOT NULL DEFAULT '', brand TEXT, name TEXT, variant_name TEXT,
  saved_at TEXT NOT NULL DEFAULT (datetime('now')), PRIMARY KEY (watch_id, variant)
);

-- Data-quality issues the admin ignores forever (/admin -> Data quality; functions/api/admin/quality-ignores.js).
-- key = "<watch id or brand:Name>|<check>", so one ignore covers that check on that watch whatever the wording of the issue.
CREATE TABLE IF NOT EXISTS quality_ignores (
  key        TEXT PRIMARY KEY,
  watch_id   TEXT,
  check_name TEXT NOT NULL,
  brand      TEXT,
  name       TEXT,
  detail     TEXT,
  ignored_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- AI review proposals (ai_review.py writes them, /admin/ai shows them; functions/api/admin/ai.js).
-- status: new (waiting), accepted, skipped. Unresolved ones are replaced by the next run; decided ones stay.
CREATE TABLE IF NOT EXISTS ai_proposals (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  run        TEXT NOT NULL,
  kind       TEXT NOT NULL,                   -- held | issue | scan | page | noprice | override
  watch_id   TEXT,
  brand      TEXT,
  name       TEXT,
  payload    TEXT NOT NULL,                   -- JSON: the whole proposal including its suggested action
  has_fix    INTEGER NOT NULL DEFAULT 0,      -- 1 when payload.suggest exists (one-click Accept)
  status     TEXT NOT NULL DEFAULT 'new' CHECK (status IN ('new', 'accepted', 'skipped')),
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  decided_at TEXT
);
CREATE INDEX IF NOT EXISTS ai_proposals_status ON ai_proposals (status, has_fix);

-- Daily Haiku page checks (verify_daily.py). Kept 30 days: the workflow deletes older rows.
CREATE TABLE IF NOT EXISTS verify_results (
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  day       TEXT NOT NULL,
  pick      TEXT NOT NULL,                    -- random | targeted | residual_comps
  watch_id  TEXT,
  brand     TEXT,
  name      TEXT,
  url       TEXT,
  model     TEXT,
  mismatches TEXT,                            -- JSON {field: {stored, page, evidence}} (short quotes only)
  checked   INTEGER NOT NULL DEFAULT 1,       -- 0 when the page could not be read
  cost_usd  REAL
);
CREATE INDEX IF NOT EXISTS verify_results_day ON verify_results (day);

-- Sites that blocked a page read (drip.py): left alone until blocked_until (7 days after the first block, 30 after a repeat).
CREATE TABLE IF NOT EXISTS drip_hosts (
  host          TEXT PRIMARY KEY,
  blocked_until TEXT NOT NULL,
  strikes       INTEGER NOT NULL DEFAULT 1,
  last_status   TEXT,
  updated_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

-- the site asks only for corrections newer than its saved copy (functions/api/overrides.js)
CREATE INDEX IF NOT EXISTS overrides_updated ON overrides (updated_at);
CREATE INDEX IF NOT EXISTS listing_reviews_decided ON listing_reviews (decided_at);
CREATE INDEX IF NOT EXISTS image_links_saved ON image_links (saved_at);

-- Watches the admin flagged while browsing the site (flag.js; queue: /admin/flags, functions/api/admin/flags.js). One open flag a watch.
CREATE TABLE IF NOT EXISTS watch_flags (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  watch_id   TEXT NOT NULL,
  reason     TEXT NOT NULL CHECK (reason IN ('picture', 'spec', 'notwatch', 'duplicate', 'other')),
  note       TEXT,
  path       TEXT,                            -- the watch's page on this site
  brand      TEXT,
  name       TEXT,
  url        TEXT,                            -- the maker's page
  image      TEXT,
  status     TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'done', 'dismissed')),
  outcome    TEXT,                            -- what was done, in words
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  decided_at TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS watch_flags_open ON watch_flags (watch_id) WHERE status = 'open';
CREATE INDEX IF NOT EXISTS watch_flags_status ON watch_flags (status);
