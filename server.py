from flask import Flask, request, jsonify
import requests
import math

app = Flask(__name__)

# Your Geoapify key
GEOAPIFY_API_KEY = "b5507f6e431b4cd3bdc10d5406b6ad93"

# In-memory storage
vehicles = {}
MIN_MOVE_METERS = 5.0  # minimum movement to update distance

def get_geoapify_distance(lat1, lon1, lat2, lon2, mode="drive"):
    url = (
        f"https://api.geoapify.com/v1/routing"
        f"?waypoints={lat1},{lon1}|{lat2},{lon2}"
        f"&mode={mode}&apiKey={GEOAPIFY_API_KEY}"
    )
    try:
        resp = requests.get(url, timeout=10).json()
        if "features" in resp and resp["features"]:
            return resp["features"][0]["properties"]["distance"]
        print("Geoapify returned empty features")
        return None
    except Exception as e:
        print("Geoapify error:", e)
        return None

def distance_between(lat1, lon1, lat2, lon2):
    # Approximate distance using simple formula to filter tiny movements
    R = 6371000  # meters
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))

@app.route("/update_location", methods=["POST"])
def update_location():
    data = request.json
    vid = data["vehicle_id"]
    lat, lon = data["latitude"], data["longitude"]
    speed = data.get("speed", 0)  # speed in m/s if provided

    if vid not in vehicles:
        vehicles[vid] = {"last": (lat, lon), "distance": 0.0}
    else:
        last_lat, last_lon = vehicles[vid]["last"]
        approx_dist = distance_between(last_lat, last_lon, lat, lon)

        # dynamic threshold
        threshold = 1.5 if speed < 2.0 else 5.0  

        if approx_dist >= threshold:
            mode = "walk" if speed < 2.0 else "drive"
            dist = get_geoapify_distance(last_lat, last_lon, lat, lon, mode=mode)

            if dist is None:  # fallback to haversine
                dist = approx_dist

            vehicles[vid]["distance"] += dist
            vehicles[vid]["last"] = (lat, lon)

    return jsonify({"status": "ok", "vehicle_id": vid, "distance_m": vehicles[vid]["distance"]})


@app.route("/get_distance/<vid>", methods=["GET"])
def get_distance(vid):
    if vid in vehicles:
        return jsonify({
            "vehicle_id": vid,
            "distance_m": vehicles[vid]["distance"]
        })
    return jsonify({"error": "vehicle not found"}), 404

@app.route("/reset/<vid>", methods=["POST"])
def reset_distance(vid):
    if vid in vehicles:
        vehicles[vid]["distance"] = 0
        return jsonify({"status": "reset", "vehicle_id": vid})
    return jsonify({"error": "vehicle not found"}), 404

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
