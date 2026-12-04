import sqlite3
from pathlib import Path
from flask import g, current_app

SCHEMA = '''
CREATE TABLE IF NOT EXISTS users (
 id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE COLLATE NOCASE,
 password_hash TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS practice_sessions (
 id TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), chapter TEXT NOT NULL,
 plan TEXT NOT NULL, mode TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 completed_at TEXT
);
CREATE TABLE IF NOT EXISTS answers (
 id INTEGER PRIMARY KEY, session_id TEXT NOT NULL REFERENCES practice_sessions(id),
 user_id INTEGER NOT NULL REFERENCES users(id), question_id TEXT NOT NULL,
 question_snapshot TEXT NOT NULL, skill TEXT NOT NULL, response TEXT NOT NULL,
 reasoning TEXT NOT NULL, confidence TEXT NOT NULL, help TEXT NOT NULL,
 hint_used INTEGER NOT NULL DEFAULT 0, correct INTEGER NOT NULL,
 points INTEGER NOT NULL, max_points INTEGER NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(session_id, question_id)
);
CREATE TABLE IF NOT EXISTS hints (
 session_id TEXT NOT NULL REFERENCES practice_sessions(id), question_id TEXT NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(session_id,question_id)
);
CREATE TABLE IF NOT EXISTS lesson_answers (
 id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), unit_id TEXT NOT NULL,
 course_fingerprint TEXT NOT NULL, question TEXT NOT NULL, answer TEXT NOT NULL,
 uncertain INTEGER NOT NULL, hint_used INTEGER NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS answers_user_skill ON answers(user_id,skill,id);
CREATE INDEX IF NOT EXISTS lessons_user ON lesson_answers(user_id,course_fingerprint,unit_id);
CREATE TABLE IF NOT EXISTS schema_migrations(version INTEGER PRIMARY KEY, applied_at TEXT DEFAULT CURRENT_TIMESTAMP);
INSERT OR IGNORE INTO schema_migrations(version) VALUES(1);
'''

INK_SCHEMA = '''
CREATE TABLE IF NOT EXISTS ink_workspaces (
 id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), context TEXT NOT NULL,
 question_snapshot TEXT NOT NULL, background TEXT NOT NULL,
 draft_document TEXT NOT NULL, draft_fields TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 0,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, UNIQUE(user_id,context)
);
CREATE TABLE IF NOT EXISTS ink_submissions (
 id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
 workspace_id INTEGER NOT NULL REFERENCES ink_workspaces(id),
 answer_id INTEGER REFERENCES answers(id), lesson_answer_id INTEGER REFERENCES lesson_answers(id),
 parent_id INTEGER REFERENCES ink_submissions(id), token TEXT NOT NULL,
 document TEXT NOT NULL, fields TEXT NOT NULL, question_snapshot TEXT NOT NULL,
 background TEXT NOT NULL, snapshot_svg TEXT NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, UNIQUE(user_id,token)
);
CREATE INDEX IF NOT EXISTS ink_owner ON ink_submissions(user_id,id);
CREATE INDEX IF NOT EXISTS ink_answer ON ink_submissions(answer_id);
'''

AI_SCHEMA = '''
CREATE TABLE IF NOT EXISTS ai_conversations (
 id TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), context_key TEXT NOT NULL,
 mode TEXT NOT NULL CHECK(mode IN ('teaching','practice')), chapter TEXT NOT NULL,
 unit_id TEXT, session_id TEXT REFERENCES practice_sessions(id), question_id TEXT,
 skills TEXT NOT NULL, context_snapshot TEXT NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, UNIQUE(user_id,context_key)
);
CREATE TABLE IF NOT EXISTS ai_messages (
 id INTEGER PRIMARY KEY, conversation_id TEXT NOT NULL REFERENCES ai_conversations(id),
 role TEXT NOT NULL CHECK(role IN ('user','assistant')), content TEXT NOT NULL,
 client_token TEXT, reply_to INTEGER REFERENCES ai_messages(id),
 evidence TEXT NOT NULL DEFAULT '{}', image_png BLOB,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(conversation_id,client_token), UNIQUE(reply_to)
);
CREATE TABLE IF NOT EXISTS ai_turns (
 id INTEGER PRIMARY KEY, user_message_id INTEGER NOT NULL UNIQUE REFERENCES ai_messages(id),
 status TEXT NOT NULL CHECK(status IN ('running','completed','failed')),
 attempt INTEGER NOT NULL DEFAULT 1, lease TEXT NOT NULL, started_at REAL NOT NULL,
 error_code TEXT, model TEXT NOT NULL, prompt_version TEXT NOT NULL,
 request_snapshot TEXT NOT NULL DEFAULT '{}', result TEXT, provider_meta TEXT,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS ai_attempts (
 id INTEGER PRIMARY KEY, turn_id INTEGER NOT NULL REFERENCES ai_turns(id),
 user_id INTEGER NOT NULL REFERENCES users(id), started_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS ai_conversations_owner ON ai_conversations(user_id);
CREATE INDEX IF NOT EXISTS ai_messages_conversation ON ai_messages(conversation_id,id);
CREATE INDEX IF NOT EXISTS ai_attempts_owner ON ai_attempts(user_id,started_at);
'''

def connect(path):
    db = sqlite3.connect(str(path), timeout=15)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    db.execute('PRAGMA busy_timeout=15000')
    return db

def init_db(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = connect(path)
    db.execute('PRAGMA journal_mode=WAL')
    db.executescript(SCHEMA)
    # Additive migration: existing accounts and submissions are never rebuilt.
    with db:
        if 'grading_status' not in {r['name'] for r in db.execute('PRAGMA table_info(answers)')}:
            db.execute("ALTER TABLE answers ADD COLUMN grading_status TEXT NOT NULL DEFAULT 'graded'")
    db.executescript(INK_SCHEMA)
    with db:
        db.execute('INSERT OR IGNORE INTO schema_migrations(version) VALUES(2)')
    db.executescript(AI_SCHEMA)
    with db:
        db.execute('INSERT OR IGNORE INTO schema_migrations(version) VALUES(3)')
    from .guided import SCHEMA as GUIDED_SCHEMA
    db.executescript(GUIDED_SCHEMA)
    with db:
        db.execute('INSERT OR IGNORE INTO schema_migrations(version) VALUES(4)')
    from .real_exams import SCHEMA as EXAM_SCHEMA
    db.executescript(EXAM_SCHEMA)
    with db:
        db.execute('INSERT OR IGNORE INTO schema_migrations(version) VALUES(5)')
    from .cpp import SCHEMA as CPP_SCHEMA
    db.executescript(CPP_SCHEMA)
    with db:
        db.execute('INSERT OR IGNORE INTO schema_migrations(version) VALUES(6)')
    from .cpp_lessons import SCHEMA as CPP_VIDEO_SCHEMA
    db.executescript(CPP_VIDEO_SCHEMA)
    with db:
        db.execute('INSERT OR IGNORE INTO schema_migrations(version) VALUES(7)')
    from .assistant_voice import SCHEMA as VOICE_SCHEMA
    db.executescript(VOICE_SCHEMA)
    with db:
        db.execute('INSERT OR IGNORE INTO schema_migrations(version) VALUES(8)')
    from .favorites import SCHEMA as FAVORITES_SCHEMA
    db.executescript(FAVORITES_SCHEMA)
    with db:
        db.execute('INSERT OR IGNORE INTO schema_migrations(version) VALUES(9)')
    from .exam_difficulty import SCHEMA as DIFFICULTY_SCHEMA
    db.executescript(DIFFICULTY_SCHEMA)
    with db:
        db.execute('INSERT OR IGNORE INTO schema_migrations(version) VALUES(10)')
    from .history import SCHEMA as HISTORY_SCHEMA
    db.executescript(HISTORY_SCHEMA)
    with db:
        db.execute('INSERT OR IGNORE INTO schema_migrations(version) VALUES(11)')
    from .math_chapters import SCHEMA as MATH_CHAPTER_SCHEMA
    db.executescript(MATH_CHAPTER_SCHEMA)
    with db:
        db.execute('INSERT OR IGNORE INTO schema_migrations(version) VALUES(12)')
    db.close()

def get_db():
    if 'db' not in g:
        g.db = connect(current_app.config['DATABASE'])
    return g.db

def close_db(_=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()
