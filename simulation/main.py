import asyncio, json, random, time, math, os, threading
import websockets
from http.server import BaseHTTPRequestHandler, HTTPServer

# -------------------------------
# 0D lumped-parameter SMR primary-system model: see plant.py.
# Demo cycle (repeats every 2 h): 20 min nominal, 60 min gradual pump
# degradation to 65 % flow (crosses the 320 degC trip set-point), 40 min hold.
# Cycle timing can be shortened for demos, e.g. SIM_CYCLE_S=1200 SIM_ONSET_S=120 SIM_RAMP_S=600
# -------------------------------
from plant import Plant

CYCLE_S = int(os.getenv("SIM_CYCLE_S", "7200"))
ONSET_S = int(os.getenv("SIM_ONSET_S", "1200"))
RAMP_S = int(os.getenv("SIM_RAMP_S", "3600"))
F_END = float(os.getenv("SIM_FLOW_END", "0.65"))

plant = Plant(ONSET_S, RAMP_S, F_END)


async def simulate():
    start_time = time.time()

    uri = os.getenv("BACKEND_WS", "ws://localhost:8080/ingest")

    print(f"🔌 Connecting to backend: {uri}")

    while True:
        try:
            async with websockets.connect(uri) as ws:
                print("✅ Connected to backend WS")

                while True:
                    t_cycle = (time.time() - start_time) % CYCLE_S
                    signals = plant.step(t_cycle)

                    payload = {
                        "ts": time.time(),
                        "reactor_id": "SMR-001",
                        "signals": signals,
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
