"""Music Queue application package."""

import os

from flask import Flask

from .config import Config
from . import db_helps
from .routes import bp as music_blueprint


def create_app(config_object=Config):
    """Application factory: wire config, database and routes together."""
    app = Flask(
        __name__,
        template_folder=Config.TEMPLATE_DIR,
        static_folder=Config.STATIC_DIR,
    )
    app.config.from_object(config_object)
    os.makedirs(app.config["MUSIC_DIR"], exist_ok=True)

    app.teardown_appcontext(db_helps.close_db)
    app.register_blueprint(music_blueprint)

    with app.app_context():
        db_helps.init_db()

    return app
