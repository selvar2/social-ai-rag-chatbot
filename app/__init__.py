"""
Application factory.

Usage::

    from app import create_app
    app = create_app()
"""

from pathlib import Path

from flask import Flask, render_template
from flask_cors import CORS

from app.config import UPLOAD_FOLDER, MAX_CONTENT_LENGTH


def create_app() -> Flask:
    """Create and configure the Flask application."""
    app = Flask(
        __name__,
        template_folder=str(Path(__file__).parent.parent / "templates"),
        static_folder=str(Path(__file__).parent.parent / "static"),
    )

    app.config["UPLOAD_FOLDER"] = str(UPLOAD_FOLDER)
    app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH

    CORS(app)

    # ── Blueprints ─────────────────────────────────────────────────────
    from app.routes.health import health_bp
    from app.routes.chat import chat_bp
    from app.routes.upload import upload_bp

    app.register_blueprint(health_bp)
    app.register_blueprint(chat_bp)
    app.register_blueprint(upload_bp)

    # ── Root route ─────────────────────────────────────────────────────
    @app.route("/")
    def index():
        return render_template("chat.html")

    return app
