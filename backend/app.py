"""Flask application factory for Sahayam: Disaster Help Network."""

from __future__ import annotations

from flask import Flask, jsonify, send_from_directory

from backend.config import FRONTEND_PUBLIC_DIR, FRONTEND_SRC_DIR, AppConfig
from backend.routes.api import api_bp
from backend.services.firebase_store import SahayamStore, create_store


def create_app(
    config: AppConfig | None = None,
    store: SahayamStore | None = None,
) -> Flask:
    """Create and configure the Flask app serving both the API and vanilla frontend."""
    app_config = config or AppConfig.from_env()
    app_store = store or create_store(app_config)

    app = Flask(__name__, static_folder=None)
    app.config["SAHAYAM_CONFIG"] = app_config
    app.config["SAHAYAM_STORE"] = app_store
    app.config["JSON_SORT_KEYS"] = False

    app.register_blueprint(api_bp)

    @app.get("/")
    def index():
        return send_from_directory(FRONTEND_PUBLIC_DIR, "index.html")

    @app.get("/manifest.webmanifest")
    def web_manifest():
        return send_from_directory(
            FRONTEND_PUBLIC_DIR,
            "manifest.webmanifest",
            mimetype="application/manifest+json",
        )

    @app.get("/sw.js")
    def service_worker():
        response = send_from_directory(
            FRONTEND_PUBLIC_DIR,
            "sw.js",
            mimetype="application/javascript",
        )
        response.headers["Cache-Control"] = "no-cache"
        response.headers["Service-Worker-Allowed"] = "/"
        return response

    @app.get("/offline.html")
    def offline_page():
        return send_from_directory(FRONTEND_PUBLIC_DIR, "offline.html")

    @app.get("/icons/<path:filename>")
    def app_icons(filename: str):
        return send_from_directory(FRONTEND_PUBLIC_DIR / "icons", filename)

    @app.get("/src/<path:filename>")
    def frontend_src(filename: str):
        return send_from_directory(FRONTEND_SRC_DIR, filename)

    @app.get("/public/<path:filename>")
    def frontend_public(filename: str):
        return send_from_directory(FRONTEND_PUBLIC_DIR, filename)

    @app.errorhandler(404)
    def not_found(_error):
        return jsonify({"error": "Resource not found."}), 404

    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        return response

    return app


app = create_app()

if __name__ == "__main__":
    cfg = app.config["SAHAYAM_CONFIG"]
    app.run(host=cfg.host, port=cfg.port, debug=cfg.debug)
