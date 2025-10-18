# import asyncio, json, math, websockets, random, time

# rod_position = 0.5  # 0.0 = full insert, 1.0 = full withdraw

# async def simulate():
#     temp = 300.0
#     pressure = 15.0
#     flux = 0.8
#     power = 100.0

#     async with websockets.connect("ws://localhost:5000/telemetry") as ws:
#         while True:
#             # basic physics-ish changes
#             power += (rod_position - 0.5) * 2
#             flux = power / 120.0
#             temp += (flux - 0.8) * 1.5 + random.uniform(-0.1, 0.1)
#             pressure = 15.0 + (temp - 300.0) * 0.02

#             data = {
#                 "ts": time.time(),
#                 "signals": {
#                     "core_temp": round(temp, 2),
#                     "pressure": round(pressure, 2),
#                     "neutron_flux": round(flux, 2),
#                     "power": round(power, 2)
#                 }
#             }

#             await ws.send(json.dumps(data))
#             await asyncio.sleep(1)

# asyncio.run(simulate())

import asyncio, json, random, time, math
import websockets

# Simple primary loop dynamics
rod_position = 0.5   # 0..1 (control rod withdrawal increases power)
power = 100.0        # MWth
temp = 300.0         # °C core outlet
pressure = 15.0      # MPa
flux = 0.8           # normalized neutron flux proxy
flow = 4200.0        # kg/s

# async def simulate():
#     uri = "ws://localhost:4000/ingest"
#     async with websockets.connect(uri) as ws:
#         while True:
#             # Dynamics (toy)
#             power += (rod_position - 0.5) * 1.2 + random.uniform(-0.15, 0.15)
#             power = max(0, power)
#             flux = max(0.0, min(1.2, power / 120.0 + random.uniform(-0.01, 0.01)))
#             temp += (flux - 0.8) * 1.4 + random.uniform(-0.12, 0.12)
#             pressure = 15.0 + (temp - 300.0) * 0.02 + random.uniform(-0.02, 0.02)
#             flow_var = math.sin(time.time()/15.0)*6.0
#             flow_cur = flow + flow_var + random.uniform(-2.0, 2.0)

#             payload = {
#                 "ts": time.time(),
#                 "reactor_id": "SMR-001",
#                 "signals": {
#                     "core_outlet_temp_C": round(temp, 2),
#                     "primary_pressure_MPa": round(pressure, 3),
#                     "primary_flow_kg_s": round(flow_cur, 2),
#                     "neutron_flux_proxy": round(flux, 3),
#                     "power_MWth": round(power, 2)
#                 },
#                 "mode": "live"
#             }
#             await ws.send(json.dumps(payload))
#             await asyncio.sleep(1.0)

async def simulate():
    global rod_position, power, temp, pressure, flux, flow
    # uri = "ws://localhost:4001/ingest"
    uri = "wss://smr-dt-backend-78914853431.us-central1.run.app/ingest"
    # uri = "wss://smr-dt-backend-78914853431.us-central1.run.app/ingest"
    # uri = os.getenv("BACKEND_WS_URL", "wss://smr-dt-backend-78914853431.us-central1.run.app/ingest")
    async with websockets.connect(uri) as ws:
        while True:
            # Dynamics (toy)
            power += (rod_position - 0.5) * 1.2 + random.uniform(-0.15, 0.15)
            power = max(0, power)
            flux = max(0.0, min(1.2, power / 120.0 + random.uniform(-0.01, 0.01)))
            temp += (flux - 0.8) * 1.4 + random.uniform(-0.12, 0.12)
            pressure = 15.0 + (temp - 300.0) * 0.02 + random.uniform(-0.02, 0.02)
            flow_var = math.sin(time.time()/15.0)*6.0
            flow_cur = flow + flow_var + random.uniform(-2.0, 2.0)

            payload = {
                "ts": time.time(),
                "reactor_id": "SMR-001",
                "signals": {
                    "core_outlet_temp_C": round(temp, 2),
                    "primary_pressure_MPa": round(pressure, 3),
                    "primary_flow_kg_s": round(flow_cur, 2),
                    "neutron_flux_proxy": round(flux, 3),
                    "power_MWth": round(power, 2)
                },
                "mode": "live"
            }
            await ws.send(json.dumps(payload))
            await asyncio.sleep(1.0)

# ✅ Now run the async function
asyncio.run(simulate())
