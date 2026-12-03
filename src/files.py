"""Helpers for uploaded audio files living in MUSIC_DIR."""

import os

from flask import current_app

from .db_helps import filename_exists


def allowed_file(filename):
    extensions = current_app.config["ALLOWED_EXTENSIONS"]
    return "." in filename and filename.rsplit(".", 1)[1].lower() in extensions


def safe_filename(name):
    """Strip paths/odd characters, but keep Unicode letters (e.g. Cyrillic)."""
    name = os.path.basename(str(name).replace("\\", "/"))
    name = "".join(
        char if char.isalnum() or char in " ._-" else "_" for char in name
    )
    while ".." in name:
        name = name.replace("..", ".")
    base, ext = os.path.splitext(name.strip(" ."))
    return (base[:100].strip(" .") or "track") + ext


def clean_title(original_filename):
    limit = current_app.config["METADATA_LIMIT"]
    return os.path.splitext(original_filename)[0].replace("_", " ").strip()[:limit]


def unique_filename(filename):
    """Avoid overwriting an existing file or reusing a name from the DB."""
    base, ext = os.path.splitext(filename)
    candidate, counter = filename, 1
    music_dir = current_app.config["MUSIC_DIR"]
    while (
        os.path.exists(os.path.join(music_dir, candidate))
        or filename_exists(candidate)
    ):
        candidate = f"{base}_{counter}{ext}"
        counter += 1
    return candidate


def save_upload(upload, filename):
    """Store an uploaded file in MUSIC_DIR; return the full path."""
    path = os.path.join(current_app.config["MUSIC_DIR"], filename)
    upload.save(path)
    return path


def remove_file(filename):
    """Remove a file from MUSIC_DIR if it is still there."""
    try:
        os.remove(os.path.join(current_app.config["MUSIC_DIR"], filename))
    except OSError:
        pass  # The queue stays consistent even if the file is already gone.
