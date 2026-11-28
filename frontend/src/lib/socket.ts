import { io, Socket } from "socket.io-client";
import { API_BASE } from "./api";

export function connectSocket(): Socket | null {
  if (import.meta.env.VITE_DEMO_MODE === "true") return null;
  const url = API_BASE;
  // const url = "https://smr-dt-backend-78914853431.us-central1.run.app";
  const socket = io(url, {
    // transports: ["websocket"],
    path: "/ui-socket", // must match backend
  });
  socket.on("connect", () => console.log("✅ Connected to backend socket"));
  // the client retries automatically; a failed attempt is expected while the backend restarts
  socket.on("connect_error", (err) =>
    console.warn("Backend socket unavailable, retrying:", err.message)
  );
  return socket;
}
