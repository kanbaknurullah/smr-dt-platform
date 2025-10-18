// Simple rolling z-score anomaly detector (no ML deps)
const windows = {
    core_outlet_temp_C: [],
    primary_pressure_MPa: [],
    primary_flow_kg_s: [],
    neutron_flux_proxy: [],
    power_MWth: []
};
const MAX_WIN = 120;
function z(val, arr) {
    const n = arr.length || 1;
    const mean = arr.reduce((a, b) => a + b, 0) / n;
    const s2 = arr.reduce((a, b) => a + (b - mean) * (b - mean), 0) / n;
    const sd = Math.sqrt(s2) || 1e-6;
    return (val - mean) / sd;
}
export function anomalyScore(t) {
    let worst = 0;
    for (const key of Object.keys(windows)) {
        const arr = windows[key];
        const v = t.signals[key];
        if (arr.length >= 10) {
            const zval = Math.abs(z(v, arr));
            worst = Math.max(worst, zval);
        }
        arr.push(v);
        if (arr.length > MAX_WIN)
            arr.shift();
    }
    return worst; // interpret >3 as anomalous
}
