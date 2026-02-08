"""
Application factory.

Usage::

    from app import create_app
    app = create_app()
"""

import os
from pathlib import Path

from flask import Flask, render_template, jsonify
from flask_cors import CORS

from app.config import UPLOAD_FOLDER, MAX_CONTENT_LENGTH, SECRET_KEY, DEBUG


def create_app() -> Flask:
    """Create and configure the Flask application."""
    app = Flask(
        __name__,
        template_folder=str(Path(__file__).parent.parent / "templates"),
        static_folder=str(Path(__file__).parent.parent / "static"),
    )

    app.config["SECRET_KEY"] = SECRET_KEY
    app.config["UPLOAD_FOLDER"] = str(UPLOAD_FOLDER)
    app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH
    app.config["DEBUG"] = DEBUG

    # CORS: restrict origins in production; allow localhost in dev
    allowed_origins = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5001,http://127.0.0.1:5001",
    ).split(",")
    CORS(app, origins=allowed_origins)

    # ── Blueprints ─────────────────────────────────────────────────────
    from app.routes.health import health_bp
    from app.routes.chat import chat_bp
    from app.routes.upload import upload_bp

    app.register_blueprint(health_bp)
    app.register_blueprint(chat_bp)
    app.register_blueprint(upload_bp)

    # ── Security headers ─────────────────────────────────────────────
    @app.after_request
    def set_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    # ── Custom error handlers (prevent stack trace leaks) ─────────
    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"error": "Not found"}), 404

    @app.errorhandler(413)
    def too_large(e):
        return jsonify({"error": "File too large"}), 413

    @app.errorhandler(500)
    def internal_error(e):
        return jsonify({"error": "Internal server error"}), 500

    # ── Root route ─────────────────────────────────────────────────────
    @app.route("/")
    def index():
        return render_template("chat.html")

    return app
