export function BrandMark({ size = 30 }: { size?: number }) {
  return (
    <div
      className="relative shrink-0 grid place-items-center"
      style={{
        width: size,
        height: size,
        borderRadius: size * 0.3,
        background: "linear-gradient(145deg, #34e07a 0%, #0a84ff 100%)",
        boxShadow: "inset 0 1px 0 rgba(255,255,255,.55), 0 6px 16px -6px rgba(10,132,255,.7)",
        color: "#fff",
        fontWeight: 800,
        fontSize: size * 0.56,
        lineHeight: 1,
        fontFamily: "var(--display)",
      }}
      aria-hidden
    >
      θ
    </div>
  );
}

export default function Brand({ size = 30 }: { size?: number }) {
  return (
    <div className="flex items-center gap-2.5">
      <BrandMark size={size} />
      <div style={{ fontFamily: "var(--display)", fontWeight: 700, fontSize: size * 0.6, letterSpacing: "-0.02em" }}>
        Theta Desk
      </div>
    </div>
  );
}
