"""
Flask API server for Nashville trash/recycling schedule lookup.
"""

import argparse

from flask import Flask, request, jsonify
from trash_pickup_service import get_schedule, suggest_addresses, fetch_events

app = Flask(__name__)


@app.route("/health")
def health():
    return jsonify({"status": "ok"})


@app.route("/schedule")
def schedule():
    address = request.args.get("address")
    if not address:
        return jsonify({"error": "Missing required 'address' parameter"}), 400
    days = int(request.args.get("days", 60))
    result = get_schedule(address, days=days)
    if "error" in result:
        return jsonify(result), 404
    return jsonify(result)


@app.route("/suggest")
def suggest():
    q = request.args.get("q")
    if not q:
        return jsonify({"error": "Missing required 'q' parameter"}), 400
    places = suggest_addresses(q)
    return jsonify({"count": len(places), "places": [p.to_dict() for p in places]})


@app.route("/events")
def events():
    place_id = request.args.get("place_id")
    service_id = request.args.get("service_id")
    if not place_id or not service_id:
        return jsonify({"error": "Missing required 'place_id' and 'service_id' parameters"}), 400
    after = request.args.get("after")
    before = request.args.get("before")
    items = fetch_events(place_id, int(service_id), after=after, before=before)
    return jsonify({"count": len(items), "events": [e.to_dict() for e in items]})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=5000)
    args = parser.parse_args()
    app.run(host=args.host, port=args.port, debug=False)
