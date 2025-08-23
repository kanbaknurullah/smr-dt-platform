import React from "react";
import LiveChart from "../components/LiveChart";
import LoopDiagram from "../components/LoopDiagram";

export default function Dashboard({ history }:{ history:any[] }) {
  const fmt = (t:number)=>new Date(t*1000).toLocaleTimeString();
  const map = (k:string)=>history.map(d=>({x:fmt(d.ts), y:d.signals[k]}));

  const latest = history[history.length-1];
  return (
    <div className="space-y-4">
      <LoopDiagram temp={latest?.signals.core_outlet_temp_C ?? 300}/>
      <div className="grid md:grid-cols-2 gap-4">
        <div className="bg-white p-3 rounded border">
          <LiveChart label="Core Outlet Temp (°C)" values={map("core_outlet_temp_C")} />
        </div>
        <div className="bg-white p-3 rounded border">
          <LiveChart label="Primary Pressure (MPa)" values={map("primary_pressure_MPa")} />
        </div>
        <div className="bg-white p-3 rounded border">
          <LiveChart label="Primary Flow (kg/s)" values={map("primary_flow_kg_s")} />
        </div>
        <div className="bg-white p-3 rounded border">
          <LiveChart label="Power (MWth)" values={map("power_MWth")} />
        </div>
      </div>

      <div className="bg-white p-3 rounded border">
        <p className="font-semibold mb-2">Latest Readings</p>
        <div className="grid grid-cols-2 md:grid-cols-5 gap-2 text-sm">
          <div>Temp: <b>{latest?.signals.core_outlet_temp_C?.toFixed(2)} °C</b></div>
          <div>Pressure: <b>{latest?.signals.primary_pressure_MPa?.toFixed(3)} MPa</b></div>
          <div>Flow: <b>{latest?.signals.primary_flow_kg_s?.toFixed(2)} kg/s</b></div>
          <div>Power: <b>{latest?.signals.power_MWth?.toFixed(2)} MWth</b></div>
          <div>Anomaly: <b>{latest?.anomaly_score?.toFixed(2)}</b></div>
        </div>
      </div>
    </div>
  );
}
