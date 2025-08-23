import React, { useMemo } from "react";
import {
  Chart as ChartJS, LineElement, CategoryScale, LinearScale, PointElement, Legend, Tooltip
} from "chart.js";
import { Line } from "react-chartjs-2";

ChartJS.register(LineElement, CategoryScale, LinearScale, PointElement, Legend, Tooltip);

export default function LiveChart({ label, values }:{label:string, values:{x:string,y:number}[]}) {
  const data = useMemo(()=>({
    labels: values.map(v=>v.x),
    datasets: [{ label, data: values.map(v=>v.y), tension: 0.2 }]
  }), [label, values]);

  const options = { responsive: true, animation: false, scales: { x: { ticks: { maxTicksLimit: 6 } } } };
  return <Line data={data} options={options as any} />;
}
