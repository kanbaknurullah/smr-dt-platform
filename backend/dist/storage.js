export const telemetryRing = [];
export const batches = [];
export function pushTelemetry(t) {
    telemetryRing.push(t);
    if (telemetryRing.length > 3600)
        telemetryRing.shift(); // keep last ~1h
}
