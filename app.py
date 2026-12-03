"""Entry point for the Music Queue application.

All logic lives in the ``src`` package:
    config.py    — settings
    db_helps.py  — PostgreSQL connection and track queries
    files.py     — uploaded-file helpers
    routes.py    — Flask routes and error handling
"""

import os

from src import create_app

app = create_app()

if __name__ == "__main__":
    app.run(
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "5000")),
        debug=os.environ.get("FLASK_DEBUG", "0") == "1",
    )
