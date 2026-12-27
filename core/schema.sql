-- 録音ファイル1つにつき1行。消えたファイルも、聴取履歴を残すため行は削除しない。
CREATE TABLE IF NOT EXISTS recordings (
    id            INTEGER PRIMARY KEY,
    path          TEXT NOT NULL UNIQUE,
    size          INTEGER NOT NULL,
    mtime_ns      INTEGER NOT NULL,
    fingerprint   TEXT NOT NULL DEFAULT '',
    file_state    TEXT NOT NULL CHECK (file_state IN ('ok', 'missing', 'error')),
    error_reason  TEXT NOT NULL DEFAULT '',
    station       TEXT NOT NULL DEFAULT '',
    program       TEXT NOT NULL DEFAULT '',
    program_key   TEXT NOT NULL DEFAULT '',   -- 表記ゆれを吸収した、番組の同一判定用
    broadcast_at  TEXT,                       -- 'YYYY-MM-DDTHH:MM'。読み取れなければNULL
    duration      REAL NOT NULL DEFAULT 0,
    is_timefree   INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_recordings_fingerprint ON recordings (fingerprint);

-- 個人もグループも区別せず、同じ「出演者」として扱う。
CREATE TABLE IF NOT EXISTS people (
    id      INTEGER PRIMARY KEY,
    name    TEXT NOT NULL,
    hidden  INTEGER NOT NULL DEFAULT 0  -- 「声優」など、出演者ではない語をタグに出さないための印
);

-- 元の表記ごとに人物を割り当てる。表記単位なので、誤って統合しても元に戻せる。
CREATE TABLE IF NOT EXISTS aliases (
    raw        TEXT PRIMARY KEY,
    match_key  TEXT NOT NULL,
    person_id  INTEGER NOT NULL REFERENCES people (id)
);
CREATE INDEX IF NOT EXISTS idx_aliases_key ON aliases (match_key);
CREATE INDEX IF NOT EXISTS idx_aliases_person ON aliases (person_id);

-- 出演者欄の原文（JSONの配列）。行がない録音は、次のスキャンで読み直す。
CREATE TABLE IF NOT EXISTS artist_tags (
    recording_id  INTEGER PRIMARY KEY REFERENCES recordings (id),
    artists       TEXT NOT NULL
);

-- 画面で直した区切り方。同じ表記なら、今後の録音にも使う。
CREATE TABLE IF NOT EXISTS corrections (
    credit  TEXT PRIMARY KEY,
    names   TEXT NOT NULL  -- 正しい名前（JSONの配列）
);

-- artist_tagsとcorrectionsから作り直す、録音ごとの出演者。
CREATE TABLE IF NOT EXISTS appearances (
    recording_id  INTEGER NOT NULL REFERENCES recordings (id),
    position      INTEGER NOT NULL,
    raw           TEXT NOT NULL REFERENCES aliases (raw),
    PRIMARY KEY (recording_id, position)
);
CREATE INDEX IF NOT EXISTS idx_appearances_raw ON appearances (raw);

-- 画面から手動で追加したゲスト。appearancesはスキャンのたびに作り直すため、分けて残す。
CREATE TABLE IF NOT EXISTS guests (
    id            INTEGER PRIMARY KEY,
    recording_id  INTEGER NOT NULL REFERENCES recordings (id),
    raw           TEXT NOT NULL REFERENCES aliases (raw),
    UNIQUE (recording_id, raw)
);

-- タグの出演者と手動のゲストを、まとめて扱うための一覧。
CREATE VIEW IF NOT EXISTS all_appearances AS
    SELECT recording_id, raw, position AS sort_order, 0 AS is_guest FROM appearances
    UNION ALL
    SELECT recording_id, raw, id AS sort_order, 1 AS is_guest FROM guests;

-- 行がなければ「未聴」。
CREATE TABLE IF NOT EXISTS playback (
    recording_id  INTEGER PRIMARY KEY REFERENCES recordings (id),
    status        TEXT NOT NULL CHECK (status IN ('unheard', 'partial', 'heard')),
    position      REAL NOT NULL DEFAULT 0,
    updated_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS program_speeds (
    program_key  TEXT PRIMARY KEY,
    speed        REAL NOT NULL
);
