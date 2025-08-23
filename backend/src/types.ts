export type Telemetry = {
  ts: number;
  reactor_id: string;
  mode: "live" | "shadow" | "scenario";
  signals: {
    core_outlet_temp_C: number;
    primary_pressure_MPa: number;
    primary_flow_kg_s: number;
    neutron_flux_proxy: number;
    power_MWth: number;
  };
};
