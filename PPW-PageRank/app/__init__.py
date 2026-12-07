import logging
import os
from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix
from config import Config
from app.extensions import db


def create_app(config_class=Config):
    """Application Factory Pattern for Flask app initialization."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Support running behind reverse proxy (Nginx) under a subpath
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

    # Ensure logs directory exists
    logs_dir = app.config.get("LOGS_DIR")
    if logs_dir:
        os.makedirs(logs_dir, exist_ok=True)

    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(),
        ],
    )

    # Initialize extensions
    db.init_app(app)
    # Ensure models are registered for create_all
    from app import models  # noqa: F401

    # Register blueprints
    from app.routes import (
        dashboard_bp,
        crawling_bp,
        pages_bp,
        graph_bp,
        analysis_bp,
        pagerank_bp,
    )

    app.register_blueprint(dashboard_bp)
    app.register_blueprint(crawling_bp)
    app.register_blueprint(pages_bp)
    app.register_blueprint(graph_bp)
    app.register_blueprint(analysis_bp)
    app.register_blueprint(pagerank_bp)

    # Auto-create tables when running in containerized/fresh DB environments
    with app.app_context():
        try:
            db.create_all()
        except Exception as e:
            app.logger.warning(f"DB init skipped: {e}")

    return app
