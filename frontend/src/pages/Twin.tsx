import React from "react";
import LiveChart from "../components/LiveChart";

export default function Twin({ history }:{ history:any[] }) {
  const fmt = (t:number)=>new Date(t*1000).toLocaleTimeString();
  const real = history.map(d=>({x:fmt(d.ts), y:d.signals.core_outlet_temp_C}));
  // toy DT prediction: smoothed version
  const twin = history.map((d,i,arr)=>{
    const win = arr.slice(Math.max(0,i-5), i+1);
    const y = win.reduce((a,b)=>a+b.signals.core_outlet_temp_C,0)/win.length;
    return {x:fmt(d.ts), y};
  });

  const merged = real.map((r,i)=>({x:r.x, yReal:r.y, yTwin:twin[i].y}));

  return (
    <div className="space-y-4">
      <div className="bg-white p-3 rounded border">
        <LiveChart label="Actual Temp (°C)" values={real} />
      </div>
      <div className="bg-white p-3 rounded border">
        <LiveChart label="Twin Temp (°C, smoothed)" values={twin} />
      </div>
      <div className="text-sm text-slate-600">
        The digital twin here is a simple smoother (MVP). In your paper build, replace this with a physics-informed estimator.
      </div>
    </div>
  );
}
