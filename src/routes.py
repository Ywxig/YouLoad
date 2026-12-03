"""HTTP layer: page, API endpoints and error handling."""

from flask import (
    Blueprint,
    current_app,
    jsonify,
    render_template,
    request,
    send_from_directory,
)
from werkzeug.exceptions import HTTPException

from . import db_helps, files

bp = Blueprint("music", __name__)


@bp.get("/")
def index():
    # Jinja2 renders the initial queue; JavaScript keeps it in sync via API.
    return render_template("index.html", tracks=db_helps.all_tracks())


@bp.get("/api/tracks")
def list_tracks():
    return jsonify(tracks=db_helps.all_tracks())


@bp.post("/api/tracks")
def add_tracks():
    """Upload one or more audio files and append them to the queue."""
    uploads = request.files.getlist("files") or request.files.getlist("file")
    uploads = [upload for upload in uploads if upload and upload.filename]
    if not uploads:
        return jsonify(error="Файлы не выбраны."), 400

    limit = current_app.config["METADATA_LIMIT"]
    artist = (request.form.get("artist") or "").strip()[:limit]
    album = (request.form.get("album") or "").strip()[:limit]
    form_title = (request.form.get("title") or "").strip()[:limit]
    # A single free-form title only makes sense for a single upload.
    use_form_title = bool(form_title) and len(uploads) == 1

    db = db_helps.get_db()
    saved, added = [], []
    try:
        for upload in uploads:
            original = files.safe_filename(upload.filename)
            if not original or not files.allowed_file(original):
                continue

            filename = files.unique_filename(original)
            files.save_upload(upload, filename)
            saved.append(filename)
            title = form_title if use_form_title else files.clean_title(original)
            added.append(
                db_helps.insert_track(filename, original, title, artist, album)
            )

        if not added:
            db.rollback()
            return jsonify(
                error="Поддерживаются только аудио-файлы (mp3, wav, ogg, …)."
            ), 400

        db.commit()
        return jsonify(added=added, tracks=db_helps.all_tracks()), 201
    except Exception:
        db.rollback()
        for filename in saved:
            files.remove_file(filename)
        raise


@bp.route("/api/tracks/<int:track_id>", methods=["PUT", "PATCH"])
def update_track(track_id):
    """Edit title / artist / album of a single track."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        data = {}

    limit = current_app.config["METADATA_LIMIT"]
    changes = {}
    for field in ("title", "artist", "album"):
        if field in data:
            if not isinstance(data[field], str):
                return jsonify(error=f"Поле «{field}» должно быть строкой."), 400
            value = data[field].strip()[:limit]
            if field == "title" and not value:
                return jsonify(error="Название не может быть пустым."), 400
            changes[field] = value

    if not changes:
        return jsonify(error="Нет полей для обновления."), 400

    track = db_helps.update_track_row(track_id, changes)
    if track is None:
        return jsonify(error="Трек не найден."), 404
    return jsonify(track=track)


@bp.delete("/api/tracks/<int:track_id>")
def delete_track(track_id):
    filename = db_helps.delete_track_row(track_id)
    if filename is None:
        return jsonify(error="Трек не найден."), 404

    files.remove_file(filename)
    return jsonify(tracks=db_helps.all_tracks())


@bp.post("/api/tracks/<int:track_id>/move")
def move_track(track_id):
    """Move a track one step up or down in the queue."""
    data = request.get_json(silent=True)
    direction = data.get("direction") if isinstance(data, dict) else None
    if direction not in ("up", "down"):
        return jsonify(error="Укажите direction: up или down."), 400

    queue = db_helps.move_track_row(track_id, direction)
    if queue is None:
        return jsonify(error="Трек не найден."), 404
    return jsonify(tracks=queue)


@bp.get("/media/<string:filename>")
def media(filename):
    # send_from_directory safely resolves the path inside MUSIC_DIR.
    return send_from_directory(current_app.config["MUSIC_DIR"], filename)


@bp.app_errorhandler(HTTPException)
def handle_http_error(error):
    """Return JSON errors for API calls, keep normal HTML for pages."""
    if request.path.startswith("/api/"):
        return jsonify(error=error.description), error.code
    return error
