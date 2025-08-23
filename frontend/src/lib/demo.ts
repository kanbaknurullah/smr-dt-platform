// Demo-mode generator (UI-only, no backend)
export type DemoSample = {
  ts: number;
  reactor_id: string;
  mode: string;
  signals: {
    core_outlet_temp_C: number;
    primary_pressure_MPa: number;
    primary_flow_kg_s: number;
    neutron_flux_proxy: number;
    power_MWth: number;
  };
  anomaly_score: number;
};

let temp = 300, pressure = 15, power = 100, flux = 0.8, flow = 4200;
export function nextDemoSample(): DemoSample {
  const drift = (Math.random()-0.5)*0.3;
  power = Math.max(0, power + drift);
  flux = Math.max(0, Math.min(1.2, power/120 + (Math.random()-0.5)*0.02));
  temp += (flux-0.8)*1.2 + (Math.random()-0.5)*0.2;
  pressure = 15 + (temp-300)*0.02 + (Math.random()-0.5)*0.04;
  flow += (Math.random()-0.5)*6;
  const a = Math.abs((temp-300)/2.5);
  return {
    ts: Date.now()/1000,
    reactor_id: "SMR-001",
    mode: "live",
    signals: {
      core_outlet_temp_C: Number(temp.toFixed(2)),
      primary_pressure_MPa: Number(pressure.toFixed(3)),
      primary_flow_kg_s: Number(flow.toFixed(2)),
      neutron_flux_proxy: Number(flux.toFixed(3)),
      power_MWth: Number(power.toFixed(2)),
    },
    anomaly_score: Number(a.toFixed(2))
  };
}
