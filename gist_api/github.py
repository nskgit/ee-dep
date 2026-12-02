"""GitHub API access: fetch a user's public gists.

API reference: https://docs.github.com/en/rest/gists/gists?apiVersion=2022-11-28
"""

import re
import time
from typing import Any

import requests

from gist_api.logger import logger

# Only letters, digits and hyphens are safe in the URL; ".." or "?" would change it.
USERNAME_PATTERN = re.compile(r"[A-Za-z0-9-]+")


def fetch_gists(
    config: dict[str, Any], username: str
) -> tuple[list[dict[str, Any]] | dict[str, str], int]:
    """Return the response body and HTTP status for a user's public gists.

    On failure the body is {"error": message}. Network errors and GitHub 5xx errors
    are retried; other errors are returned at once.
    """
    if not USERNAME_PATTERN.fullmatch(username):
        logger.warning("Rejected invalid username: %r", username)
        return {"error": "Invalid GitHub username"}, 400

    url = f"{config['github_api_url']}/users/{username}/gists"
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    # A token is optional; it raises GitHub's rate limit.
    if config["github_token"]:
        headers["Authorization"] = f"Bearer {config['github_token']}"

    # Retries allowed after the first attempt.
    retries_left = config["max_retries"]

    # Call GitHub, retrying temporary failures after a short wait.
    while True:
        try:
            # Bandit B113 is a false positive: the timeout is set below, from config.
            response = requests.get(  # nosec B113
                url,
                headers=headers,
                params={"per_page": config["per_page"]},
                timeout=config["request_timeout"],
            )
        except requests.Timeout as error:
            # GitHub sent no reply, so there is no response code to pass on.
            logger.error("GitHub request failed: %s", error)
            message = "GitHub did not respond in time"
            response_code = 504
        except requests.ConnectionError as error:
            # No reply here either.
            logger.error("GitHub request failed: %s", error)
            message = "GitHub could not be reached"
            response_code = 502
        else:
            response_code = response.status_code
            if response_code == 200:
                logger.info(f"GitHub response is successful - {response_code}")
                break  # Success: parse the response below.

            message = f"GitHub returned {response_code} {response.reason} for user '{username}'"
            logger.error("GitHub request failed: %s", message)

            # Rate limited: GitHub sends 429, or sets X-RateLimit-Remaining to 0; do not retry.
            if response_code == 429 or response.headers.get("X-RateLimit-Remaining") == "0":
                message = "GitHub rate limit reached, try again later"
                return {"error": message}, 429

            # Client errors such as 404 are final: return GitHub's own status.
            if response_code < 500:
                return {"error": message}, response_code

        # Temporary failure: give up when retries run out, otherwise wait and retry.
        if retries_left == 0:
            return {"error": f"{message}, try again later"}, response_code
        retries_left -= 1
        time.sleep(config["retry_delay"])

    # Keep only the fields this API exposes.
    gists = []
    for gist in response.json():
        gists.append(
            {
                "id": gist.get("id"),
                "description": gist.get("description"),
                "html_url": gist.get("html_url"),
                "public": gist.get("public"),
                "created_at": gist.get("created_at"),
                "updated_at": gist.get("updated_at"),
                "comments": gist.get("comments"),
                "files": sorted(gist.get("files", {})),  # File names only, sorted.
            }
        )

    if gists:
        logger.info("Fetched %d gists for user %s", len(gists), username)
    else:
        logger.info("User %s has no public gists", username)

    return gists, response_code
