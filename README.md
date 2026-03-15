# trash-pickup

Look up Nashville trash and recycling pickup schedules by address.

Queries the [ReCollect API](https://api.recollect.net) used by Nashville's official [Waste Services Recycling App](https://www.nashville.gov/departments/waste-services/trash-and-recycling-services/recycling-app).

## Requirements

- Docker and Docker Compose
- `jq` and `curl` (for the CLI script)

## Quick Start

```bash
docker compose up -d
./trash-pickup.sh -a "1000 fatherland"
```

## CLI Usage

```
Usage: trash-pickup.sh -a <address> [-d <days>] [-l]

Options:
  -a <address>   Address to look up (required unless -l is used)
  -d <days>      Number of days to show (default: 60)
  -l             List upcoming events in raw JSON
  -s <query>     Search/suggest addresses matching query
  -h             Show this help
```

## Examples

```bash
# Look up schedule for an address
./trash-pickup.sh -a "500 interstate"

# Show next 30 days only
./trash-pickup.sh -a "1000 fatherland" -d 30

# Search for matching addresses
./trash-pickup.sh -s "100 main"

# Raw JSON output
./trash-pickup.sh -a "1000 fatherland" -l
```

## API Endpoints

The Flask API runs on port 5003 and exposes:

- `GET /health` — health check
- `GET /schedule?address=<address>&days=<days>` — full schedule lookup
- `GET /suggest?q=<query>` — address autocomplete
- `GET /events?place_id=<id>&service_id=<id>&after=<date>&before=<date>` — raw events

## Data Source

Schedule data comes from [ReCollect](https://recollect.net), the platform behind Nashville's official waste collection app. As of February 2026, Nashville shifted to a new collection schedule with weekly trash and biweekly recycling pickup.
