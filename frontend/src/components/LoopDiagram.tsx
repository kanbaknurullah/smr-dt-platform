export default function LoopDiagram({ temp }:{ temp:number }) {
  // color tint by temperature
  const hue = Math.max(0, 230 - Math.min(60, Math.floor((temp-290))));
  return (
    <div className="w-full flex justify-center">
      <svg width="420" height="180">
        <defs>
          <linearGradient id="coolant" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stopColor={`hsl(${hue},70%,55%)`} />
            <stop offset="100%" stopColor={`hsl(${hue+30},70%,55%)`} />
          </linearGradient>
        </defs>
        <rect x="20" y="50" width="380" height="80" rx="40" fill="url(#coolant)" />
        <circle cx="60" cy="90" r="24" fill="#111" />
        <text x="60" y="95" textAnchor="middle" fontSize="10" fill="white">Core</text>
        <circle cx="360" cy="90" r="24" fill="#333" />
        <text x="360" y="95" textAnchor="middle" fontSize="10" fill="white">HX</text>
      </svg>
    </div>
  );
}
