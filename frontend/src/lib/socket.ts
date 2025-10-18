import { io, Socket } from "socket.io-client";

export function connectSocket(): Socket | null {
  if (import.meta.env.VITE_DEMO_MODE === "true") return null;
  // const url = import.meta.env.VITE_BACKEND_URL || "http://localhost:4000";
  const url = "https://smr-dt-backend-78914853431.us-central1.run.app";
  const socket = io(url, {
    // transports: ["websocket"],
    path: "/ui-socket", // must match backend
  });
  socket.on("telemetry", (data) => {
    console.log("📡 Received telemetry:", data);
    // Use this to update UI/reactive stores etc.
  });
  socket.on("connect", () => console.log("✅ Connected to backend socket"));
  socket.on("connect_error", (err) =>
    console.error("❌ Socket error:", err.message)
  );
  return socket;
}
