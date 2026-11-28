import express from "express";
import cors from "cors";
import { Server } from "socket.io";
import { WebSocketServer } from "ws";

import { PORT } from "./config.js";
import { Telemetry } from "./types.js";
import { pushTelemetry } from "./storage.js";
import { anomalyScore, THRESHOLD, PERSIST, ENVELOPE } from "./anomaly.js";
import { pushToBatch, startBatcher } from "./notarizer.js";
import routes from "./routes.js";
import { getContracts } from "./chain.js";
import dotenv from "dotenv";
dotenv.config();

const app = express();
app.use(cors());
app.use(express.json());
app.get("/api/health", (_req, res) => res.json({ ok: true }));
app.use("/api", routes);
app.get("/ingest", (_req, res) => res.sendStatus(200));

const server = app.listen(PORT, "0.0.0.0", () =>
  console.log(`Backend listening on http://localhost:${PORT}`)
);

// Socket.IO for UI clients
const io = new Server(server, { cors: { origin: "*" }, path: "/ui-socket" });

io.on("connection", (socket) => {
  console.log("✅ UI client connected:", socket.id);
});

// WS server for simulator ingest. It must not attach to the HTTP server directly:
// a path-bound ws server rejects every other upgrade (writing a 400 into the
// socket), which corrupts Socket.IO's /ui-socket handshake ("Invalid frame
// header") and forces the dashboard onto HTTP long-polling. Route /ingest only.
const ingestServer = new WebSocketServer({ noServer: true });
server.on("upgrade", (req, socket, head) => {
  const path = new URL(req.url ?? "/", "http://localhost").pathname;
  if (path === "/ingest") {
    ingestServer.handleUpgrade(req, socket, head, (ws) => ingestServer.emit("connection", ws, req));
  }
  // other paths (e.g. /ui-socket) are handled by Socket.IO's own upgrade listener
});

let above = 0;          // consecutive samples above the anomaly threshold
let lastGuardTx = 0;    // rate-limit on-chain envelope records

ingestServer.on("connection", (ws) => {
  ws.on("message", (raw: Buffer) => {
    let doc: Telemetry;
    try {
      doc = JSON.parse(raw.toString());
    } catch (e) {
      console.error("bad message:", e);
      return;
    }
    const a = anomalyScore(doc);
    const payload = { ...doc, anomaly_score: Number(a.toFixed(2)) };
    pushTelemetry(payload as any);
    pushToBatch(payload);
    io.emit("telemetry", payload);

    // alert once when the score has stayed above the threshold for PERSIST samples
    above = a > THRESHOLD ? above + 1 : 0;
    if (above === PERSIST) {
      io.emit("alert", { ts: doc.ts, type: "anomaly", score: a });
      console.log(`anomaly alert: score ${a.toFixed(2)}`, payload.signals);
    }

    // record envelope breaches on-chain (outside the ingest path, at most every 10 s)
    const s = payload.signals;
    const t = Math.round(s.core_outlet_temp_C), p = Math.round(s.primary_pressure_MPa), f = Math.round(s.neutron_flux_proxy);
    const breach = t > ENVELOPE.tempC || p > ENVELOPE.pressureMPa || f > ENVELOPE.flux;
    if (breach && Date.now() - lastGuardTx > 10_000) {
      lastGuardTx = Date.now();
      const { guard } = getContracts();
      guard
        .check(t, p, f)
        .then((tx: any) => tx.wait())
        .then(() => io.emit("alert", { ts: doc.ts, type: "envelope breach (on-chain)", score: a }))
        .catch((e: any) => console.error("guardian check failed:", e?.shortMessage || e?.message));
    }
  });
});

startBatcher();
