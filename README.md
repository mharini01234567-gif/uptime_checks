# uptime_checks


# PySentinel – Computer & Website Monitor

Week 3 upgrade of the Week 2 project. PySentinel checks local system health and website availability from one command-line application.

## Features

- Disk free-space, folder-size, and large-file monitoring
- Website HTTP GET checks using `requests`
- HTTP status validation (2xx is reachable; other status codes fail)
- Response-time measurement and configurable slow-response warnings
- Separate timeout, connection-error, and general request-error handling
- Website results appended to `uptime.csv`
- Per-site uptime percentage and average response-time report
- JSON history of the latest 50 monitoring runs and `--summary` failure report

## Installation

Python 3.8 or newer is required.

```bash
python -m pip install -r requirements.txt
```

## Run

```bash
python main.py
python main.py --report
python main.py --summary
```

Every website request uses the configured timeout. A failed request is recorded as `FAIL`; it does not stop the remaining checks.

## Configuration

Edit `config.json`:

- `sites`: URL strings, or objects containing `url` and optional `expected_word`
- `website_timeout_seconds`: maximum wait for each request (default: 5)
- `slow_response_ms`: responses slower than this are marked `WARN` (default: 2000)
- The remaining settings control disk, folder, and large-file thresholds.

Example optional expected-word check:

```json
{
  "sites": [
    {
      "url": "https://www.python.org",
      "expected_word": "Python"
    }
  ]
}
```

The sample configuration includes a deliberately invalid `.invalid` domain to demonstrate connection failure handling. Replace or remove it if desired.

## Website status and report rules

- `OK`: HTTP 2xx and response within the configured threshold
- `WARN`: HTTP 2xx but slower than the threshold
- `FAIL`: non-2xx HTTP status, timeout, connection error, other request error, or missing configured expected text

The report counts all 2xx responses as uptime, including slow 2xx responses marked `WARN`. Non-2xx and requests with no response count as downtime. Average response time uses rows where a response time was measured; network failures are excluded.

## Output files

- `history.json`: latest 50 complete monitoring runs
- `uptime.csv`: timestamp, URL, HTTP status code, response time (ms), status, and detail
- `requirements.txt`: third-party dependency list

Keep the JSON and CSV output files beside `main.py`. Folder/file sizes use MiB (1024 × 1024 bytes).
