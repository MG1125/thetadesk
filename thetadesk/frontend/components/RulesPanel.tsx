import type { Regime, Rule, RuleStatus } from "@/lib/types";
import { RULES } from "@/lib/mockData";

interface Props {
  regime: Regime | null;
  skew?: number | null;
}

const STATUS_STYLES: Record<RuleStatus, { bg: string; color: string; label: string }> = {
  ok:   { bg: "var(--green-glow)", color: "var(--green)", label: "Pass" },
  warn: { bg: "var(--amber-glow)", color: "var(--amber)", label: "Watch" },
  fail: { bg: "var(--red-glow)",   color: "var(--red)",   label: "Fail" },
};

const PERF = [
  { label: "Monthly Win Rate", value: "71%",    positive: true },
  { label: "Avg Win",          value: "+$118",  positive: true },
  { label: "Avg Loss",         value: "-$210",  positive: false },
  { label: "Profit Factor",    value: "1.82",   positive: true },
];

const CREDIT_REGIMES = new Set(["MEAN_REVERTING", "HIGH_VOL_FEAR", "TRENDING_BULL"]);

function buildLiveRules(regime: Regime, skew: number | null | undefined): Rule[] {
  const { ivr, inputs, regime: key } = regime;

  const ivrStatus: RuleStatus    = ivr >= 40 ? "ok" : ivr >= 25 ? "warn" : "fail";
  const vixStatus: RuleStatus    = inputs.vix < 22 ? "ok" : inputs.vix < 28 ? "warn" : "fail";
  const regimeStatus: RuleStatus = CREDIT_REGIMES.has(key) ? "ok" : "warn";
  const structStatus: RuleStatus = inputs.contango ? "ok" : "warn";

  let skewStatus: RuleStatus = "warn";
  if (skew != null) {
    skewStatus = skew < 1.25 ? "ok" : skew < 1.50 ? "warn" : "fail";
  }

  return [
    { lbl: `IV Rank ${ivr} — ${ivr >= 40 ? "elevated" : ivr >= 25 ? "moderate" : "low"}`,    status: ivrStatus },
    { lbl: `VIX ${inputs.vix.toFixed(1)} — ${vixStatus === "ok" ? "calm" : vixStatus === "warn" ? "elevated" : "fearful"}`, status: vixStatus },
    { lbl: `Regime: ${regime.label}`,                                                          status: regimeStatus },
    { lbl: `Vol term structure: ${inputs.contango ? "contango" : "backwardation"}`,            status: structStatus },
    { lbl: skew != null ? `P/C skew ${skew.toFixed(2)} — ${skewStatus === "ok" ? "balanced" : skewStatus === "warn" ? "put bid" : "fear spike"}` : "P/C skew — unavailable", status: skewStatus },
  ];
}

interface PanelProps extends Props {
  /** Larger type and account summary for the full-screen tab on iPhone. */
  large?: boolean;
}

export default function RulesPanel({ regime, skew, large = false }: PanelProps) {
  const rules: Rule[] = regime ? buildLiveRules(regime, skew) : RULES;
  const passCount = rules.filter((r) => r.status === "ok").length;
  const overall = passCount >= 4 ? "var(--green)" : passCount >= 2 ? "var(--amber)" : "var(--red)";

  return (
    <div>
      <div className="flex items-baseline justify-between" style={{ marginBottom: 12 }}>
        <h2 style={{ fontFamily: "var(--display)", fontSize: large ? 28 : 17, fontWeight: 700, letterSpacing: "-0.02em" }}>
          Risk Rules
        </h2>
        <span className="pill num" style={{ color: overall, background: `color-mix(in srgb, ${overall} 15%, transparent)` }}>
          {passCount} / {rules.length} pass
        </span>
      </div>

      {large && regime && (
        <div className="tint" style={{ padding: "12px 14px", marginBottom: 12, borderRadius: 16 }}>
          <div className="caption" style={{ fontSize: 10 }}>Market regime</div>
          <div style={{ fontSize: 16, fontWeight: 650, marginTop: 2 }}>{regime.label}</div>
          <div style={{ fontSize: 13, color: "var(--text-secondary)", marginTop: 4, lineHeight: 1.5 }}>{regime.description}</div>
        </div>
      )}

      <div className="tint" style={{ borderRadius: 16, overflow: "hidden" }}>
        {rules.map((r, i) => {
          const s = STATUS_STYLES[r.status];
          return (
            <div
              key={i}
              className="flex items-center justify-between gap-3 hairline-b last:border-b-0"
              style={{ padding: large ? "13px 14px" : "10px 12px", minHeight: large ? 48 : 0 }}
            >
              <div style={{ fontSize: large ? 14 : 12.5, color: "var(--text-secondary)", lineHeight: 1.35 }}>{r.lbl}</div>
              <span className="pill shrink-0" style={{ background: s.bg, color: s.color, fontSize: 11 }}>
                <span className="rounded-full" style={{ width: 6, height: 6, background: s.color }} />
                {s.label}
              </span>
            </div>
          );
        })}
      </div>

      <div className="caption" style={{ margin: "18px 0 8px 4px" }}>Performance</div>
      <div className="grid grid-cols-2 gap-2">
        {PERF.map((r) => (
          <div key={r.label} className="tint" style={{ padding: "10px 12px", borderRadius: 14 }}>
            <div className="caption" style={{ fontSize: 9.5 }}>{r.label}</div>
            <div className="num" style={{ fontSize: large ? 20 : 16, fontWeight: 700, marginTop: 2, color: r.positive ? "var(--green)" : "var(--red)" }}>
              {r.value}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
