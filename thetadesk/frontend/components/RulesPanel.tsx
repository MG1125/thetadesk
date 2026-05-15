import type { Regime, Rule, RuleStatus } from "@/lib/types";
import { RULES } from "@/lib/mockData";

interface Props {
  regime: Regime | null;
  skew?: number | null;
}

const STATUS_STYLES: Record<RuleStatus, { bg: string; color: string; label: string }> = {
  ok:   { bg: "var(--green-glow)", color: "var(--green)", label: "✓ PASS" },
  warn: { bg: "var(--amber-glow)", color: "var(--amber)", label: "⚠ WARN" },
  fail: { bg: "var(--red-glow)",   color: "var(--red)",   label: "✕ FAIL" },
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

export default function RulesPanel({ regime, skew }: Props) {
  const rules: Rule[]  = regime ? buildLiveRules(regime, skew) : RULES;
  const passCount      = rules.filter((r) => r.status === "ok").length;

  return (
    <div className="shrink-0" style={{ borderBottom: "1px solid var(--border)" }}>
      {/* Panel header */}
      <div
        className="flex items-center justify-between"
        style={{ padding: "10px 14px", borderBottom: "1px solid var(--border)", background: "var(--bg-panel)" }}
      >
        <div
          style={{
            fontFamily: "var(--sans)",
            fontSize: 10,
            fontWeight: 700,
            textTransform: "uppercase",
            letterSpacing: "1.5px",
            color: "var(--text-secondary)",
          }}
        >
          Risk Rules
        </div>
        <div
          style={{
            fontSize: 9,
            background: "var(--bg-active)",
            color: passCount >= 4 ? "var(--green)" : passCount >= 2 ? "var(--amber)" : "var(--red)",
            border: "1px solid var(--border-bright)",
            padding: "2px 8px",
            borderRadius: 20,
          }}
        >
          {passCount} / {rules.length} OK
        </div>
      </div>

      {/* Rules list */}
      <div style={{ padding: "10px 14px" }}>
        {rules.map((r, i) => {
          const s = STATUS_STYLES[r.status];
          return (
            <div
              key={i}
              className="flex items-center justify-between"
              style={{
                padding: "6px 0",
                borderBottom: i < rules.length - 1 ? "1px solid var(--border)" : "none",
              }}
            >
              <div style={{ fontSize: 10, color: "var(--text-secondary)", flex: 1, paddingRight: 8 }}>{r.lbl}</div>
              <div
                style={{
                  fontSize: 9,
                  padding: "2px 8px",
                  borderRadius: 2,
                  fontWeight: 600,
                  background: s.bg,
                  color: s.color,
                  flexShrink: 0,
                }}
              >
                {s.label}
              </div>
            </div>
          );
        })}
      </div>

      {/* Performance mini */}
      <div style={{ padding: "10px 14px", borderTop: "1px solid var(--border)" }}>
        {PERF.map((r) => (
          <div key={r.label} className="flex justify-between" style={{ padding: "4px 0" }}>
            <div style={{ fontSize: 10, color: "var(--text-secondary)" }}>{r.label}</div>
            <div
              style={{
                fontSize: 10,
                fontWeight: 600,
                color: r.positive ? "var(--green)" : "var(--red)",
              }}
            >
              {r.value}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
