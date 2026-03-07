import asyncio, json, random, time, math, os, threading
import websockets
from http.server import BaseHTTPRequestHandler, HTTPServer

# -------------------------------
# Simulation parameters
# -------------------------------
rod_position = 0.5
power = 100.0
temp = 300.0
pressure = 15.0
flux = 0.8
flow = 4200.0

async def simulate():
    global rod_position, power, temp, pressure, flux, flow
    start_time = time.time()

    uri = "ws://localhost:8080/ingest"

    print(f"🔌 Connecting to backend: {uri}")

    while True:
        try:
            async with websockets.connect(uri) as ws:
                print("✅ Connected to backend WS")

                degradation_start = 1200
                pump_efficiency = 1.0

                while True:
                    sim_time = int(time.time() - start_time)
                    # sim_time = int(time.time())
                    if sim_time > degradation_start:
                        pump_efficiency -= 0.00005
                        pump_efficiency = max(0.7, pump_efficiency)
                    power += (rod_position - 0.5) * 1.2 + random.uniform(-0.15, 0.15)
                    power = max(0, power)

                    flux = max(0.0, min(1.2, power / 120.0 + random.uniform(-0.01, 0.01)))
                    temp += (flux - 0.8) * 1.4 + random.uniform(-0.12, 0.12)
                    pressure = 15.0 + (temp - 300.0) * 0.02 + random.uniform(-0.02, 0.02)

                    flow_var = math.sin(time.time() / 15.0) * 6.0
                    flow_cur = flow * pump_efficiency + flow_var + random.uniform(-2.0, 2.0)
                    # flow_cur = flow + flow_var + random.uniform(-2.0, 2.0)

                    payload = {
                        "ts": time.time(),
                        "reactor_id": "SMR-001",
                        "signals": {
                            "core_outlet_temp_C": round(temp, 2),
                            "primary_pressure_MPa": round(pressure, 3),
                            "primary_flow_kg_s": round(flow_cur, 2),
                            "neutron_flux_proxy": round(flux, 3),
                            "power_MWth": round(power, 2),
                        },
                        "mode": "live",
                    }

                    await ws.send(json.dumps(payload))
                    print("📤 Sent telemetry:", payload["signals"])

                    await asyncio.sleep(1.0)

        except Exception as e:
            print(f"⚠️ WebSocket error: {e}, retrying in 5s...")
            await asyncio.sleep(5)

# -------------------------------
# Keep-alive HTTP server
# -------------------------------
class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")

def start_http_server():
    port = int(os.getenv("PORT", "4001"))  # Cloud Run sets PORT env var
    server = HTTPServer(("0.0.0.0", port), HealthHandler)
    print(f"🌐 HTTP health endpoint running on port {port}")
    server.serve_forever()

# -------------------------------
# Entry point
# -------------------------------
if __name__ == "__main__":
    # Start simulator in background thread
    threading.Thread(target=lambda: asyncio.run(simulate()), daemon=True).start()

    # Start the dummy HTTP server (so Cloud Run detects the port)
    start_http_server()
