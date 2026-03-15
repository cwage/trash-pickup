#!/bin/bash
#
# CLI for querying Nashville trash/recycling pickup schedules.
# Queries the local Flask API which proxies the ReCollect API.
#

API_BASE="http://127.0.0.1:5003"

usage() {
    echo "Usage: trash-pickup.sh -a <address> [-d <days>] [-l]"
    echo ""
    echo "Options:"
    echo "  -a <address>   Address to look up (required unless -l is used)"
    echo "  -d <days>      Number of days to show (default: 60)"
    echo "  -l             List upcoming events in raw JSON"
    echo "  -s <query>     Search/suggest addresses matching query"
    echo "  -h             Show this help"
    echo ""
    echo "Examples:"
    echo "  trash-pickup.sh -a '1000 fatherland'"
    echo "  trash-pickup.sh -a '500 interstate' -d 30"
    echo "  trash-pickup.sh -s '100 main'"
    exit 0
}

check_api() {
    if ! curl -sf "$API_BASE/health" > /dev/null 2>&1; then
        echo "ERROR: API is not running at $API_BASE"
        echo ""
        echo "Start it with:"
        echo "  cd $(dirname "$0") && docker compose up -d"
        exit 1
    fi
}

format_date() {
    local iso_date="$1"
    TZ="America/Chicago" date -d "$iso_date" "+%A, %B %-d, %Y" 2>/dev/null || echo "$iso_date"
}

days_until() {
    local iso_date="$1"
    local target_epoch=$(date -d "$iso_date" +%s 2>/dev/null) || return
    local now_epoch=$(date +%s)
    local diff=$(( (target_epoch - now_epoch) / 86400 ))
    if [ "$diff" -eq 0 ]; then
        echo "today"
    elif [ "$diff" -eq 1 ]; then
        echo "tomorrow"
    else
        echo "in $diff days"
    fi
}

print_schedule() {
    local json="$1"

    local resolved=$(echo "$json" | jq -r '.resolved_address')
    local query=$(echo "$json" | jq -r '.query_address')
    local event_count=$(echo "$json" | jq -r '.event_count')
    local match_count=$(echo "$json" | jq -r '.all_matches | length')

    echo "═══════════════════════════════════════════════════════════════"
    echo "  Nashville Trash & Recycling Schedule"
    echo "═══════════════════════════════════════════════════════════════"
    echo ""
    echo "  Address: $resolved"
    if [ "$match_count" -gt 1 ]; then
        echo "  (matched $match_count addresses, showing first)"
    fi
    echo ""

    # Show next pickups summary
    echo "  ┌─────────────────────────────────────────────────────────┐"
    local next_trash=$(echo "$json" | jq -r '.next_pickups.Trash // empty')
    local next_recycle=$(echo "$json" | jq -r '.next_pickups.Recycling // empty')

    if [ -n "$next_trash" ]; then
        local trash_fmt=$(format_date "$next_trash")
        local trash_rel=$(days_until "$next_trash")
        echo "  │  Next Trash:     $trash_fmt ($trash_rel)"
    fi
    if [ -n "$next_recycle" ]; then
        local recycle_fmt=$(format_date "$next_recycle")
        local recycle_rel=$(days_until "$next_recycle")
        echo "  │  Next Recycling: $recycle_fmt ($recycle_rel)"
    fi

    # Show any other service types
    echo "$json" | jq -r '.next_pickups | to_entries[] | select(.key != "Trash" and .key != "Recycling") | "\(.key)|\(.value)"' | while IFS='|' read -r svc day; do
        local fmt=$(format_date "$day")
        local rel=$(days_until "$day")
        echo "  │  Next $svc: $fmt ($rel)"
    done

    echo "  └─────────────────────────────────────────────────────────┘"
    echo ""

    # Show upcoming schedule
    echo "  Upcoming Schedule ($event_count events):"
    echo "  ───────────────────────────────────────────────────────────"

    echo "$json" | jq -c '.events[]' | while read -r event; do
        local day=$(echo "$event" | jq -r '.day')
        local services=$(echo "$event" | jq -r '.services | join(", ")')
        local day_fmt=$(format_date "$day")
        local day_rel=$(days_until "$day")

        # Color-code by service type
        local marker="  "
        if echo "$services" | grep -q "Recycling"; then
            marker="♻ "
        fi
        if echo "$services" | grep -q "Trash"; then
            marker="🗑${marker}"
        fi

        printf "  %-34s  %-24s  %s\n" "$day_fmt" "$services" "($day_rel)"
    done

    echo ""
}

# Parse arguments
ADDRESS=""
DAYS=60
LIST=false
SUGGEST=""

while getopts "a:d:ls:h" opt; do
    case $opt in
        a) ADDRESS="$OPTARG" ;;
        d) DAYS="$OPTARG" ;;
        l) LIST=true ;;
        s) SUGGEST="$OPTARG" ;;
        h) usage ;;
        *) usage ;;
    esac
done

if [ -z "$ADDRESS" ] && [ "$LIST" = false ] && [ -z "$SUGGEST" ]; then
    usage
fi

check_api

# Address suggestion mode
if [ -n "$SUGGEST" ]; then
    encoded=$(echo "$SUGGEST" | tr -d '\n' | jq -sRr @uri)
    result=$(curl -sf "$API_BASE/suggest?q=$encoded")
    count=$(echo "$result" | jq -r '.count')
    echo "Found $count matching addresses:"
    echo ""
    echo "$result" | jq -r '.places[] | "  \(.name)"'
    exit 0
fi

# Schedule lookup
if [ -n "$ADDRESS" ]; then
    encoded=$(echo "$ADDRESS" | tr -d '\n' | jq -sRr @uri)
    result=$(curl -s "$API_BASE/schedule?address=$encoded&days=$DAYS")

    if [ $? -ne 0 ] || [ -z "$result" ]; then
        echo "ERROR: Failed to query API"
        exit 1
    fi

    error=$(echo "$result" | jq -r '.error // empty')
    if [ -n "$error" ]; then
        echo "ERROR: $error"
        echo "Try a different address or use -s to search for matching addresses."
        exit 1
    fi

    if [ "$LIST" = true ]; then
        echo "$result" | jq .
    else
        print_schedule "$result"
    fi
    exit 0
fi
