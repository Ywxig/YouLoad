"""PostgreSQL connection handling and all track/queue queries.

Uses Flask's ``current_app`` / ``g`` instead of a module-level ``app``, so the
module can be imported by the application factory without circular imports.
"""

import time
from urllib.parse import quote

import psycopg
from flask import current_app, g
from psycopg.rows import dict_row

_CREATE_TABLE = """
    CREATE TABLE IF NOT EXISTS tracks (
        id            SERIAL PRIMARY KEY,
        filename      TEXT NOT NULL UNIQUE,
        original_name TEXT NOT NULL,
        title         TEXT NOT NULL,
        artist        TEXT NOT NULL DEFAULT '',
        album         TEXT NOT NULL DEFAULT '',
        position      INTEGER NOT NULL
    )
"""
# Serialises CREATE TABLE when several gunicorn workers boot at the same time.
_INIT_LOCK_ID = 8675309


def get_db():
    """Open a connection for the current request (stored on Flask's g)."""
    if "db" not in g:
        g.db = psycopg.connect(
            current_app.config["DATABASE_URL"], row_factory=dict_row
        )
    return g.db


def close_db(_error=None):
    """Close the connection at the end of a request / app context."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def _discard_connection():
    """Drop a connection left behind by a failed init attempt."""
    db = g.pop("db", None)
    if db is not None:
        try:
            db.close()
        except Exception:
            pass


def init_db():
    """Create the table, waiting for PostgreSQL to become available.

    Must be called inside an app context (``create_app`` does this).
    """
    deadline = time.monotonic() + current_app.config["DB_INIT_TIMEOUT"]
    while True:
        try:
            db = get_db()
            with db.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_xact_lock(%s)", (_INIT_LOCK_ID,))
                cursor.execute(_CREATE_TABLE)
            db.commit()
            return
        except psycopg.OperationalError as error:
            _discard_connection()
            if time.monotonic() >= deadline:
                raise
            current_app.logger.warning("Waiting for PostgreSQL: %s", error)
            time.sleep(1)


def serialize(row):
    """Convert a DB row into the JSON shape used by the frontend."""
    data = dict(row)
    data["url"] = "/media/" + quote(data["filename"])
    return data


def all_tracks():
    rows = get_db().execute("SELECT * FROM tracks ORDER BY position, id").fetchall()
    return [serialize(row) for row in rows]


def find_track(track_id):
    row = get_db().execute(
        "SELECT * FROM tracks WHERE id = %s", (track_id,)
    ).fetchone()
    return serialize(row) if row else None


def filename_exists(filename):
    return get_db().execute(
        "SELECT 1 FROM tracks WHERE filename = %s", (filename,)
    ).fetchone() is not None


def next_position(db):
    row = db.execute(
        "SELECT COALESCE(MAX(position), -1) + 1 AS next_pos FROM tracks"
    ).fetchone()
    return row["next_pos"]


def normalize_positions(db):
    """Re-number the queue to 0..n-1 after a delete."""
    rows = db.execute("SELECT id FROM tracks ORDER BY position, id").fetchall()
    with db.cursor() as cursor:
        cursor.executemany(
            "UPDATE tracks SET position = %s WHERE id = %s",
            [(index, row["id"]) for index, row in enumerate(rows)],
        )


def insert_track(filename, original_name, title, artist, album):
    """Append a track to the end of the queue and return the created row."""
    db = get_db()
    cursor = db.execute(
        """INSERT INTO tracks
           (filename, original_name, title, artist, album, position)
           VALUES (%s, %s, %s, %s, %s, %s)
           RETURNING *""",
        (filename, original_name, title, artist, album, next_position(db)),
    )
    return serialize(cursor.fetchone())


def update_track_row(track_id, changes):
    """Update the given fields; return the track, or None if it doesn't exist."""
    db = get_db()
    if not db.execute(
        "SELECT 1 FROM tracks WHERE id = %s", (track_id,)
    ).fetchone():
        return None

    assignments = ", ".join(f"{field} = %s" for field in changes)
    db.execute(
        f"UPDATE tracks SET {assignments} WHERE id = %s",
        (*changes.values(), track_id),
    )
    db.commit()
    return find_track(track_id)


def delete_track_row(track_id):
    """Delete a track; return its filename, or None if it doesn't exist."""
    db = get_db()
    row = db.execute(
        "SELECT filename FROM tracks WHERE id = %s", (track_id,)
    ).fetchone()
    if row is None:
        return None

    db.execute("DELETE FROM tracks WHERE id = %s", (track_id,))
    normalize_positions(db)
    db.commit()
    return row["filename"]


def move_track_row(track_id, direction):
    """Move a track one step up/down; return the queue, or None if not found."""
    queue = all_tracks()
    index = next((i for i, t in enumerate(queue) if t["id"] == track_id), None)
    if index is None:
        return None

    target = index - 1 if direction == "up" else index + 1
    if 0 <= target < len(queue):
        queue[index], queue[target] = queue[target], queue[index]
        db = get_db()
        with db.cursor() as cursor:
            cursor.executemany(
                "UPDATE tracks SET position = %s WHERE id = %s",
                [(position, t["id"]) for position, t in enumerate(queue)],
            )
        db.commit()
    return all_tracks()
