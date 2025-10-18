import express from "express";
import cors from "cors";
import { Server } from "socket.io";
import { WebSocketServer } from "ws";
import { PORT } from "./config.js";
import { pushTelemetry } from "./storage.js";
import { anomalyScore } from "./anomaly.js";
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
const server = app.listen(PORT, "0.0.0.0", () => console.log(`Backend listening on http://localhost:${PORT}`));
// Socket.IO for UI clients
const io = new Server(server, { cors: { origin: "*" }, path: "/ui-socket" });
io.on("connection", (socket) => {
    console.log("✅ UI client connected:", socket.id);
});
// WS server for simulator ingest
const ingestServer = new WebSocketServer({ server, path: "/ingest" });
ingestServer.on("connection", (ws) => {
    ws.on("message", async (raw) => {
        try {
            const doc = JSON.parse(raw.toString());
            // compute anomaly score
            const a = anomalyScore(doc);
            const payload = { ...doc, anomaly_score: Number(a.toFixed(2)) };
            const { guard } = getContracts();
            await guard.check(Math.round(payload.signals.core_outlet_temp_C), Math.round(payload.signals.primary_pressure_MPa), Math.round(payload.signals.neutron_flux_proxy));
            pushTelemetry(payload);
            pushToBatch(payload);
            io.emit("telemetry", payload);
            if (a > 3) {
                io.emit("alert", { ts: doc.ts, type: "anomaly", score: a });
                console.log("Telemetry received:", payload.signals);
            }
        }
        catch (e) {
            console.error("bad message:", e);
        }
    });
});
startBatcher();
