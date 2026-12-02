# Gist API

HTTP service that returns a GitHub user's public gists as JSON. It is a small Flask application, served by gunicorn, that calls the GitHub REST API and returns a trimmed, consistent response.

```text
GET /<user>   ->   [{"id": "...", "description": "...", "files": ["..."], ...}]
```

## Requirements

| Method | Needs | Use for |
|---|---|---|
| [Docker](#run-with-docker) | Docker with Compose | Running the service |
| [Local](#run-locally) | Python 3.11 or newer | Development and tests |
| [make](#make-targets) | `make`, plus one of the above | Shortcuts for both |

Dependencies are installed into the container or into a local `.venv` folder, never globally.

## Run with Docker

```bash
docker compose up --build
```

The service listens on <http://localhost:8080>.

### Verify

| Command | Expected result |
|---|---|
| `curl http://localhost:8080/health` | `{"status":"ok"}` |
| `curl http://localhost:8080/octocat` | A JSON list of gists |
| `curl http://localhost:8080/bad_name` | `{"error":"Invalid GitHub username"}` |

After a few seconds, `docker compose ps` reports the container as `healthy`.

### Build the image without Compose

```bash
docker build -t gist-api .
docker run --rm -p 8080:8080 gist-api
```

Stop it with `Ctrl+C`. The container removes itself.

### Clean up

Stop the service with `Ctrl+C`, then remove the container and network:

```bash
docker compose down
```

## Run locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
gunicorn -b 127.0.0.1:8080 "gist_api.app:create_app()"
```

Verify with the commands in the table above.

### Test

In a second terminal, with the virtual environment active:

```bash
source .venv/bin/activate
pytest -v
```

The tests fake the GitHub API and need no network access.

### Clean up

Stop the service with `Ctrl+C`, then remove the virtual environment and the log folder:

```bash
deactivate
rm -rf .venv logs
```

## make targets

`make help` lists all targets.

| Target | Action | Equivalent to |
|---|---|---|
| `make install` | Create `.venv` and install dependencies | Run locally, setup |
| `make serve` | Run the service without Docker | Run locally, start |
| `make test` | Run the tests | Run locally, test |
| `make check` | Lint, tests, code security scan and dependency audit | |
| `make run` | Build the image and start the container | Run with Docker |
| `make build` | Build the image only | |
| `make stop` | Stop and remove the container | Run with Docker, clean up |
| `make clean` | Remove caches, logs and `.venv` | Run locally, clean up |

Clean up after using make:

```bash
make stop
make clean
```

Run `make stop` only after `make run`. If the virtual environment is active in your shell, also run `deactivate`; make cannot do that for you.

## API

| Request | Response |
|---|---|
| `GET /<user>` | The user's public gists as a JSON list; `[]` if the user has none |
| `GET /health` | `{"status": "ok"}` |

Example response:

```json
[
  {
    "id": "abc123",
    "description": "Hello world",
    "html_url": "https://gist.github.com/octocat/abc123",
    "public": true,
    "created_at": "2020-01-01T00:00:00Z",
    "updated_at": "2020-01-02T00:00:00Z",
    "comments": 2,
    "files": ["about.md", "hello.rb"]
  }
]
```

Errors are returned as `{"error": "message"}`.

| Status | Meaning |
|---|---|
| 400 | The username contains invalid characters |
| 404 | The GitHub user or the path does not exist |
| 405 | The HTTP method is not allowed |
| 429 | GitHub's rate limit was reached |
| 502 | GitHub could not be reached |
| 504 | GitHub did not respond in time |

Any other error from GitHub, such as 401 or 503, is returned with GitHub's own status and reason.

## Configuration

Settings come from environment variables, so the same build runs in every environment.

| Variable | Default | Purpose |
|---|---|---|
| `GITHUB_TOKEN` | none | Optional. Raises the GitHub rate limit from 60 to 5,000 requests per hour |
| `GITHUB_API_URL` | `https://api.github.com` | GitHub API address |
| `GISTS_PER_PAGE` | `100` | Number of gists requested from GitHub |
| `LOG_LEVEL` | `INFO` | Log verbosity |
| `LOG_FILE` | `logs/gist_api.log` | Log file path; set it empty to log to the console only |
| `PORT` | `8080` | Port to listen on in the container |
| `WEB_CONCURRENCY` | `2` | Number of worker processes in the container |

Example with a token:

```bash
GITHUB_TOKEN=<token> docker compose up --build
```

## Operations

- **Logging:** application logs go to the console and to the log file in one layout. Inside the container the file is `/home/appuser/logs/gist_api.log`. gunicorn's own and request log lines go to the console only.
- **Health:** `GET /health` does not call GitHub. The container health check calls it every 30 seconds.
- **Timeouts and retries:** GitHub gets 5 seconds to accept a connection and 5 seconds for each wait for data. Timeouts, connection errors and GitHub 5xx responses are retried 3 times, 2 seconds apart. Other errors are not retried. If GitHub does not respond at all, the request gives up after about 26 seconds, below gunicorn's default 30-second worker timeout.
- **Rate limits:** unauthenticated callers share GitHub's limit of 60 requests per hour per address. Set `GITHUB_TOKEN` to raise it.
- **Container:** listens on port 8080, runs as a non-root user (uid 10001) and starts gunicorn directly, so it shuts down cleanly on a stop signal.

## Known limitations

- Only the first page of gists is returned, up to 100.
- Responses are not cached, so every request calls GitHub.
- Only public gists are returned.
- gunicorn runs on Unix-like systems only. On Windows, use Docker.
- The timeout and retry settings are fixed in `gist_api/config.py`.
- The service has no authentication or rate limiting of its own, and no metrics endpoint.
- There is no CI/CD pipeline, dependency lock file or image scan yet.
