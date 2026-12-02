"""Mock data shared by the tests."""

MOCK_USER = "octocat"
MOCK_UNKNOWN_USER = "no-such-user"
MOCK_TOKEN = "test-token"

MOCK_CONFIG = {
    "github_api_url": "https://api.github.test",
    "github_token": "",
    "request_timeout": 1.0,
    "max_retries": 3,
    "retry_delay": 0,  # No waiting between retries in tests.
    "per_page": 100,
}

# One gist as GitHub returns it, including a field this API does not expose.
MOCK_GIST = {
    "id": "abc123",
    "description": "Hello world",
    "html_url": "https://gist.github.com/octocat/abc123",
    "public": True,
    "created_at": "2020-01-01T00:00:00Z",
    "updated_at": "2020-01-02T00:00:00Z",
    "comments": 2,
    "files": {"hello.rb": {}, "about.md": {}},
    "node_id": "not-exposed",
}

# The same gist as this API returns it.
EXPECTED_GIST = {
    "id": "abc123",
    "description": "Hello world",
    "html_url": "https://gist.github.com/octocat/abc123",
    "public": True,
    "created_at": "2020-01-01T00:00:00Z",
    "updated_at": "2020-01-02T00:00:00Z",
    "comments": 2,
    "files": ["about.md", "hello.rb"],
}

RATE_LIMIT_HEADERS = {"X-RateLimit-Remaining": "0"}
