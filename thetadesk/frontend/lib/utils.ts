export function ivrColor(v: number): string {
  if (v >= 70) return "var(--red)";
  if (v >= 50) return "var(--amber)";
  return "var(--green)";
}

export function biasColor(bias: "bull" | "bear" | "neutral"): string {
  if (bias === "bull") return "var(--green)";
  if (bias === "bear") return "var(--red)";
  return "var(--amber)";
}

export function biasBg(bias: "bull" | "bear" | "neutral"): string {
  if (bias === "bull") return "var(--green-glow)";
  if (bias === "bear") return "var(--red-glow)";
  return "var(--amber-glow)";
}

export function biasBorder(bias: "bull" | "bear" | "neutral"): string {
  if (bias === "bull") return "var(--green-dim)";
  if (bias === "bear") return "var(--red-dim)";
  return "var(--amber)";
}
