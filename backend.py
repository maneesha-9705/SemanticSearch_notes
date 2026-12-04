import sqlite3
import numpy as np
from sentence_transformers import SentenceTransformer

DB_PATH = "notes.db"
_model = None

def get_model():
    global _model
    if _model is None:
        _model = SentenceTransformer("all-MiniLM-L6-v2")
    return _model

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    conn = get_connection()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS notes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        content TEXT NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS chunks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        note_id INTEGER NOT NULL,
        chunk_text TEXT NOT NULL,
        embedding BLOB,
        FOREIGN KEY (note_id) REFERENCES notes(id) ON DELETE CASCADE
    );
    """)
    conn.execute("INSERT OR IGNORE INTO users (id, username, password_hash) VALUES (1, 'demo', 'x')")
    conn.commit()
    conn.close()

# ---------- CRUD ----------
def add_note(user_id, title, content):
    conn = get_connection()
    cur = conn.execute("INSERT INTO notes (user_id, title, content) VALUES (?, ?, ?)",
                       (user_id, title, content))
    conn.commit()
    note_id = cur.lastrowid
    conn.close()
    return note_id

def list_notes(user_id):
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, title, content, created_at, updated_at FROM notes "
        "WHERE user_id = ? ORDER BY updated_at DESC, id DESC", (user_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_note(note_id, user_id):
    conn = get_connection()
    row = conn.execute("SELECT * FROM notes WHERE id = ? AND user_id = ?",
                       (note_id, user_id)).fetchone()
    conn.close()
    return dict(row) if row else None

def update_note(note_id, user_id, title, content):
    conn = get_connection()
    cur = conn.execute(
        "UPDATE notes SET title = ?, content = ?, updated_at = CURRENT_TIMESTAMP "
        "WHERE id = ? AND user_id = ?", (title, content, note_id, user_id))
    conn.commit()
    ok = cur.rowcount > 0
    conn.close()
    return ok

def delete_note(note_id, user_id):
    conn = get_connection()
    cur = conn.execute("DELETE FROM notes WHERE id = ? AND user_id = ?", (note_id, user_id))
    conn.commit()
    ok = cur.rowcount > 0
    conn.close()
    return ok

# ---------- search ----------
def keyword_search(user_id, query):
    conn = get_connection()
    like = f"%{query}%"
    rows = conn.execute(
        "SELECT id, title, content FROM notes "
        "WHERE user_id = ? AND (title LIKE ? OR content LIKE ?)",
        (user_id, like, like)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def chunk_text(text, max_words=120, overlap=20):
    words = text.split()
    if len(words) <= max_words:
        return [text.strip()]
    chunks, step = [], max_words - overlap
    for start in range(0, len(words), step):
        chunks.append(" ".join(words[start:start + max_words]))
        if start + max_words >= len(words):
            break
    return chunks

def index_note(note_id):
    conn = get_connection()
    note = conn.execute("SELECT title, content FROM notes WHERE id = ?", (note_id,)).fetchone()
    if note is None:
        conn.close()
        return 0
    conn.execute("DELETE FROM chunks WHERE note_id = ?", (note_id,))
    pieces = chunk_text(note["content"])
    texts = [f"{note['title']}. {p}" for p in pieces]
    vectors = get_model().encode(texts, normalize_embeddings=True)
    for piece, vec in zip(pieces, vectors):
        conn.execute("INSERT INTO chunks (note_id, chunk_text, embedding) VALUES (?, ?, ?)",
                     (note_id, piece, vec.astype(np.float32).tobytes()))
    conn.commit()
    conn.close()
    return len(pieces)

def reindex_all():
    conn = get_connection()
    ids = [r["id"] for r in conn.execute("SELECT id FROM notes").fetchall()]
    conn.close()
    for nid in ids:
        index_note(nid)
    return len(ids)

def semantic_search(user_id, query, top_k=5):
    conn = get_connection()
    rows = conn.execute(
        "SELECT c.note_id, c.chunk_text, c.embedding, n.title, n.content "
        "FROM chunks c JOIN notes n ON n.id = c.note_id WHERE n.user_id = ?",
        (user_id,)).fetchall()
    conn.close()
    if not rows:
        return []
    matrix = np.vstack([np.frombuffer(r["embedding"], dtype=np.float32) for r in rows])
    q = get_model().encode(query, normalize_embeddings=True)
    scores = matrix @ q
    best = {}
    for r, s in zip(rows, scores):
        if r["note_id"] not in best or s > best[r["note_id"]]["score"]:
            best[r["note_id"]] = {"note_id": r["note_id"], "title": r["title"],
                                  "content": r["content"], "chunk_text": r["chunk_text"],
                                  "score": float(s)}
    return sorted(best.values(), key=lambda x: x["score"], reverse=True)[:top_k]

def add_note_indexed(user_id, title, content):
    note_id = add_note(user_id, title, content)
    index_note(note_id)
    return note_id

def update_note_indexed(note_id, user_id, title, content):
    ok = update_note(note_id, user_id, title, content)
    if ok:
        index_note(note_id)
    return ok
