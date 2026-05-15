const META = [
  { label: "Portfolio", value: "$24,814",   color: "var(--text-primary)" },
  { label: "Day P&L",   value: "+$143.20",  color: "var(--green)" },
  { label: "Open Risk", value: "$1,240",    color: "var(--amber)" },
  { label: "Positions", value: "2 / 5",     color: "var(--text-primary)" },
];

export default function Header() {
  return (
    <header
      className="flex items-center px-5 shrink-0"
      style={{ background: "var(--bg-panel)", borderBottom: "1px solid var(--border)" }}
    >
      {/* Logo */}
      <div
        className="mr-5 shrink-0"
        style={{
          fontFamily: "var(--sans)",
          fontSize: 17,
          fontWeight: 800,
          color: "var(--green)",
          letterSpacing: "-0.5px",
        }}
      >
        THETA
        <span style={{ color: "var(--text-secondary)", fontWeight: 400 }}>DESK</span>
      </div>

      {/* Live status */}
      <div
        className="flex items-center gap-2 mr-auto"
        style={{ fontSize: 11, color: "var(--text-secondary)" }}
      >
        <div
          className="w-[7px] h-[7px] rounded-full shrink-0"
          style={{
            background: "var(--green)",
            boxShadow: "0 0 10px var(--green)",
            animation: "pulse 2s infinite",
          }}
        />
        NYSE MARKET OPEN
      </div>

      {/* Portfolio meta */}
      <div className="flex gap-6">
        {META.map((item) => (
          <div key={item.label} className="flex flex-col items-end">
            <div
              style={{
                fontSize: 9,
                textTransform: "uppercase",
                letterSpacing: 1,
                color: "var(--text-dim)",
              }}
            >
              {item.label}
            </div>
            <div style={{ fontSize: 12, marginTop: 1, color: item.color }}>
              {item.value}
            </div>
          </div>
        ))}
      </div>
    </header>
  );
}
