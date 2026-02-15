from flask import Flask, request, jsonify, render_template_string
from datetime import datetime
import requests
import time
import os

app = Flask(__name__)

# ==========================
# EMAILJS CONFIG (Render Env Vars)
# ==========================
EMAILJS_PUBLIC_KEY = os.environ.get("EMAILJS_PUBLIC_KEY", "YOUR_PUBLIC_KEY")
EMAILJS_SERVICE_ID = os.environ.get("EMAILJS_SERVICE_ID", "YOUR_SERVICE_ID")
EMAILJS_TEMPLATE_ID = os.environ.get("EMAILJS_TEMPLATE_ID", "YOUR_TEMPLATE_ID")

# ==========================
# SOIL DRY THRESHOLDS
# ==========================
SOIL_DRY_LEVELS = {
    "Sandy": 10,
    "Clay": 30,
    "Loamy": 25
}

# ==========================
# IN-MEMORY DATABASE
# ==========================
plants = {
    1: {
        "name": "Demo Plant",
        "soil": "Loamy",
        "sensorData": {"soilMoisture": 0, "temperature": 0, "humidity": 0},
        "lastWatered": None,
        "wateringLogs": {},
        "lastAlert": None
    }
}

# ==========================
# SIMPLE UI
# ==========================
HTML_PAGE = """
<!DOCTYPE html>
<html>
<head>
<title>SOILISM</title>
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<style>
body{font-family:Arial;background:#d9d6cf;text-align:center;padding:20px}
.card{background:white;padding:20px;border-radius:10px;max-width:400px;margin:auto}
h2{margin-top:0}
</style>
</head>
<body>
<div class="card">
<h2>🌱 SOILISM Dashboard</h2>
<div id="data">Loading...</div>
</div>

<script>
function loadData(){
fetch("/plants")
.then(res=>res.json())
.then(data=>{
const p=data["1"];
document.getElementById("data").innerHTML=
"💧 Soil: "+p.sensorData.soilMoisture+"%<br>"+
"🌡 Temp: "+p.sensorData.temperature+"°C<br>"+
"🌫 Humidity: "+p.sensorData.humidity+"%<br>"+
"🕒 Last Watered: "+(p.lastWatered||"Never");
});
}
setInterval(loadData,2000);
loadData();
</script>
</body>
</html>
"""

# ==========================
# EMAIL FUNCTION
# ==========================
def send_email_notification(plant):
    if "YOUR_PUBLIC_KEY" in EMAILJS_PUBLIC_KEY:
        print("⚠ EmailJS keys not configured. Skipping email.")
        return

    payload = {
        "service_id": EMAILJS_SERVICE_ID,
        "template_id": EMAILJS_TEMPLATE_ID,
        "user_id": EMAILJS_PUBLIC_KEY,
        "template_params": {
            "plant_name": plant["name"],
            "soil_type": plant["soil"],
            "soil_moisture": plant["sensorData"]["soilMoisture"],
            "temperature": plant["sensorData"]["temperature"],
            "humidity": plant["sensorData"]["humidity"],
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
    }

    try:
        requests.post(
            "https://api.emailjs.com/api/v1.0/email/send",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=10
        )
        print("✅ Email sent")
    except Exception as e:
        print("❌ Email error:", e)

# ==========================
# ROUTES
# ==========================

@app.route("/")
def index():
    return render_template_string(HTML_PAGE)

@app.route("/plants")
def get_plants():
    return jsonify(plants)

@app.route("/sensor", methods=["POST"])
def receive_sensor():
    data = request.get_json(force=True)

    plants[1]["sensorData"] = {
        "soilMoisture": int(data.get("soilMoisture", 0)),
        "temperature": float(data.get("temperature", 0)),
        "humidity": float(data.get("humidity", 0))
    }

    plant = plants[1]
    threshold = SOIL_DRY_LEVELS.get(plant["soil"], 25)
    soil = plant["sensorData"]["soilMoisture"]

    # Email cooldown: 1 hour
    if soil <= threshold:
        now = time.time()
        last = plant.get("lastAlert")

        if not last or now - last > 3600:
            send_email_notification(plant)
            plant["lastAlert"] = now

    return jsonify({"status": "received", "sensorData": plants[1]["sensorData"]})

@app.route("/water", methods=["POST"])
def water():
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    plants[1]["lastWatered"] = now
    plants[1]["wateringLogs"][now] = {"time": now}
    return jsonify({"status": "water logged"})

# ==========================
# START SERVER (FOR RENDER)
# ==========================
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))   # REQUIRED by Render
    app.run(host="0.0.0.0", port=port)
