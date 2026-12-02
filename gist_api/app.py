"""Flask application factory and routes."""

from typing import Any

from flask import Flask, Response, jsonify
from werkzeug.exceptions import HTTPException

from gist_api.config import load_config
from gist_api.github import fetch_gists
from gist_api.logger import logger


def create_app(config: dict[str, Any] | None = None) -> Flask:
    """Create the application, using environment config unless one is given."""
    config = config or load_config()

    app = Flask(__name__)
    logger.info("Application started, GitHub API: %s", config["github_api_url"])

    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException) -> tuple[Response, int]:
        """Return HTTP errors such as 400, 404, 405 and 502 as JSON."""
        return jsonify(error=error.description), error.code

    @app.get("/health")
    def health() -> Response:
        """Report that the service is running, without calling GitHub."""
        return jsonify(status="ok")

    @app.get("/<username>")
    def user_gists(username: str) -> tuple[Response, int]:
        """Return the user's public gists."""
        # fetch_gists returns the JSON body and the HTTP status to send back.
        body, status = fetch_gists(config, username)
        return jsonify(body), status

    return app
