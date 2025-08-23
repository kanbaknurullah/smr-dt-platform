import express from "express";
import cors from "cors";
import { Server } from "socket.io";
import { WebSocketServer } from "ws";

import { PORT } from "./config";
import { Telemetry } from "./types";
import { pushTelemetry } from "./storage";
import { anomalyScore } from "./anomaly";
import { pushToBatch, startBatcher } from "./notarizer";
import routes from "./routes";

const app = express();
app.use(cors());
app.use(express.json());
app.get("/api/health", (_req, res) => res.json({ ok: true }));
app.use("/api", routes);

const server = app.listen(PORT, () =>
  console.log(`Backend listening on http://localhost:${PORT}`)
);

// Socket.IO for UI clients
const io = new Server(server, { cors: { origin: "*" }, path: "/ui-socket" });

io.on("connection", (socket) => {
  console.log("✅ UI client connected:", socket.id);
});

// WS server for simulator ingest
const ingestServer = new WebSocketServer({ port: 4001, path: "/ingest" });

ingestServer.on("connection", (ws) => {
  ws.on("message", (raw: Buffer) => {
    try {
      const doc: Telemetry = JSON.parse(raw.toString());
      // compute anomaly score
      const a = anomalyScore(doc);
      const payload = { ...doc, anomaly_score: Number(a.toFixed(2)) };
      pushTelemetry(payload as any);
      pushToBatch(payload);
      io.emit("telemetry", payload);
      if (a > 3) {
        io.emit("alert", { ts: doc.ts, type: "anomaly", score: a });
        console.log("Telemetry received:", payload.signals);
      }
    } catch (e) {
      console.error("bad message:", e);
    }
  });
});

startBatcher();