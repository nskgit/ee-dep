"""GitHub client tests: what is sent to GitHub, and how retries behave."""

import logging
from collections.abc import Callable
from typing import Any
from unittest.mock import MagicMock

import pytest
import requests

from gist_api.github import fetch_gists

FakeGitHub = Callable[..., MagicMock]
MakeResponse = Callable[..., requests.Response]


def test_sends_expected_request(config: dict[str, Any], fake_github: FakeGitHub) -> None:
    github = fake_github()

    fetch_gists(config, "octocat")

    assert github.call_args.args == ("https://api.github.test/users/octocat/gists",)
    assert github.call_args.kwargs["params"] == {"per_page": 100}
    assert github.call_args.kwargs["timeout"] == 1.0
    assert "Authorization" not in github.call_args.kwargs["headers"]


def test_sends_token_but_never_logs_it(
    config: dict[str, Any], fake_github: FakeGitHub, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.ERROR)
    github = fake_github(401)
    config["github_token"] = "test-token"

    fetch_gists(config, "octocat")

    assert github.call_args.kwargs["headers"]["Authorization"] == "Bearer test-token"
    assert "GitHub request failed" in caplog.text
    assert "test-token" not in caplog.text


def test_retries_until_github_recovers(
    config: dict[str, Any], fake_github: FakeGitHub, make_response: MakeResponse
) -> None:
    github = fake_github()
    github.side_effect = [requests.ConnectionError(), make_response(500), make_response(200)]

    _, status = fetch_gists(config, "octocat")

    assert status == 200
    assert github.call_count == 3


def test_gives_up_after_three_retries(
    config: dict[str, Any], fake_github: FakeGitHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    waits: list[float] = []
    monkeypatch.setattr("gist_api.github.time.sleep", waits.append)
    config["retry_delay"] = 2.0
    github = fake_github(500)

    _, status = fetch_gists(config, "octocat")

    assert status == 500
    assert github.call_count == 4
    assert waits == [2.0, 2.0, 2.0]


@pytest.mark.parametrize("github_status", [404, 429])
def test_does_not_retry_client_errors(
    config: dict[str, Any], fake_github: FakeGitHub, github_status: int
) -> None:
    github = fake_github(github_status)

    fetch_gists(config, "octocat")

    assert github.call_count == 1
