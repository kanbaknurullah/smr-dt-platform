import asyncio, json, random, time, math, os, threading
import websockets
from http.server import BaseHTTPRequestHandler, HTTPServer

# -------------------------------
# 0D lumped-parameter SMR primary-system model (manuscript Eqs. 1-3, Table 2;
# identical to experiments_v2/src/smr_model.py)
#   C dT/dt = P - m * cp * (T - T_in),   P = P0 * (1 + alpha_T * (T - T0))
# Demo cycle (repeats every 2 h): 20 min nominal, 60 min gradual pump
# degradation to 65 % flow (crosses the 320 degC trip set-point), 40 min hold.
# -------------------------------
P0 = 160e6        # W
C = 3.5e8         # J/K
CP = 5.2e3        # J/(kg K)
M0 = 770.0        # kg/s
T_IN = 265.0      # degC
ALPHA_T = -3.5e-4 # 1/K
T0 = T_IN + P0 / (M0 * CP)   # ~305 degC
# Cycle timing can be shortened for demos, e.g. SIM_CYCLE_S=1200 SIM_ONSET_S=120 SIM_RAMP_S=600
CYCLE_S = int(os.getenv("SIM_CYCLE_S", "7200"))
ONSET_S = int(os.getenv("SIM_ONSET_S", "1200"))
RAMP_S = int(os.getenv("SIM_RAMP_S", "3600"))
F_END = float(os.getenv("SIM_FLOW_END", "0.65"))

temp = T0
power = P0


def flow_fraction(t_cycle: float) -> float:
    r = min(max((t_cycle - ONSET_S) / RAMP_S, 0.0), 1.0)
    return 1.0 - (1.0 - F_END) * r


async def simulate():
    global power, temp
    start_time = time.time()

    uri = os.getenv("BACKEND_WS", "ws://localhost:8080/ingest")

    print(f"🔌 Connecting to backend: {uri}")

    while True:
        try:
            async with websockets.connect(uri) as ws:
                print("✅ Connected to backend WS")

                while True:
                    t_cycle = (time.time() - start_time) % CYCLE_S
                    if t_cycle < 1.5:          # new cycle: plant restored to nominal
                        temp = T0
                    m_true = M0 * flow_fraction(t_cycle) * (1 + random.gauss(0, 0.003))
                    power = P0 * (1 + ALPHA_T * (temp - T0)) * (1 + random.gauss(0, 0.002))
                    temp += (power - m_true * CP * (temp - T_IN)) / C      # dt = 1 s

                    flux = power / P0 * 0.8
                    pressure = 15.0 + (temp - T0) * 0.02 + random.gauss(0, 0.01)
                    temp_meas = temp + random.gauss(0, 0.3)
                    flow_cur = m_true * (1 + random.gauss(0, 0.01))

                    payload = {
                        "ts": time.time(),
                        "reactor_id": "SMR-001",
                        "signals": {
                            "core_outlet_temp_C": round(temp_meas, 2),
                            "primary_pressure_MPa": round(pressure, 3),
                            "primary_flow_kg_s": round(flow_cur, 2),
                            "neutron_flux_proxy": round(flux, 3),
                            "power_MWth": round(power / 1e6 * (1 + random.gauss(0, 0.005)), 2),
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
