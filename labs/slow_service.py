"""A stand-in for a slow partner API. Run it with: python labs/slow_service.py

SLOW=wine   makes that partner take 5 seconds
BROKEN=wine makes that partner answer 500
"""
import os
import time

from flask import Flask, jsonify, request

app = Flask(__name__)


@app.get("/<kind>/<int:recipe_id>")
def answer(kind, recipe_id):
    if kind == os.environ.get("BROKEN"):
        return jsonify({"error": "Broken"}), 500
    delay = 5 if kind == os.environ.get("SLOW") else 0.5
    time.sleep(float(request.args.get("delay", delay)))
    if kind == "nutrition":
        return jsonify({"calories": 300 + recipe_id})
    if kind == "price":
        return jsonify({"total": 4.5 + recipe_id})
    if kind == "wine":
        return jsonify({"pairing": "Riesling"})
    return jsonify({"error": "Not found"}), 404


if __name__ == "__main__":
    app.run(port=5001, threaded=True)
