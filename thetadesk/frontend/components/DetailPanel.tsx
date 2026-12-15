"use client";

import { useState, useCallback } from "react";
import type { Trade, Regime, ReportData } from "@/lib/types";
import type { ThesisResult } from "@/lib/api";
import { fetchReport } from "@/lib/api";
import { ivrColor, biasColor } from "@/lib/utils";
import ReportModal from "./ReportModal";
import ScoreRing from "./ScoreRing";
import { IconCheck, IconClose, IconDoc, IconPlus, IconSparkle, IconWarn } from "./Icons";

interface Props {
  trade: Trade | null;
  tickerPct: number;
  aiThesis?: ThesisResult | null;
  thesisLoading?: boolean;
  regime?: Regime | null;
  onSave?: (trade: Trade) => void;
  /** Present when shown as an iPhone sheet: renders the grabber + close button. */
  onClose?: () => void;
  onSkip?: () => void;
}

const REGIME_COLOR: Record<string, string> = {
  green: "var(--green)",
  red: "var(--red)",
  amber: "var(--amber)",
  blue: "var(--blue)",
};

const tintOf = (c: string, pct = 15) => `color-mix(in srgb, ${c} ${pct}%, transparent)`;

export default function DetailPanel({
  trade,
  tickerPct,
  aiThesis,
  thesisLoading,
  regime,
  onSave,
  onClose,
  onSkip,
}: Props) {
  const [reportOpen, setReportOpen] = useState(false);
  const [report, setReport] = useState<ReportData | null>(null);
  const [reportLoading, setReportLoading] = useState(false);
  const [reportError, setReportError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  const displayThesis = aiThesis?.thesis ?? trade?.thesis ?? "";
  const displayInvalidation = aiThesis?.invalidation ?? trade?.invalidation ?? [];
  const displayCautions = aiThesis?.cautions ?? trade?.cautions ?? [];
  const showAiBadge = !!aiThesis;

  const handleSave = useCallback(() => {
    if (!trade || !onSave) return;
    onSave(trade);
    setSaved(true);
    setTimeout(() => setSaved(false), 2500);
  }, [trade, onSave]);

  const handleGenerateReport = async () => {
    if (!trade) return;
    setReportOpen(true);
    setReport(null);
    setReportError(null);
    setReportLoading(true);
    try {
      setReport(await fetchReport(trade as unknown as Record<string, unknown>, regime));
    } catch (e) {
      setReportError(e instanceof Error ? e.message : "Couldn't generate the brief.");
    } finally {
      setReportLoading(false);
    }
  };

  if (!trade) {
    return (
      <div className="grid place-items-center h-full" style={{ color: "var(--text-dim)" }}>
        <div className="text-center">
          <div style={{ fontSize: 40, opacity: 0.3 }}>θ</div>
          <p style={{ fontSize: 14, marginTop: 6 }}>Select a setup</p>
        </div>
      </div>
    );
  }

  const color = biasColor(trade.bias);
  const rr = trade.maxGain ? (trade.maxLoss / trade.maxGain).toFixed(1) : "—";
  const lossPct = (trade.maxLoss / (trade.maxLoss + trade.maxGain || 1)) * 100;
  const regimeColor = regime ? REGIME_COLOR[regime.color] || "var(--text-secondary)" : "";

  return (
    <>
      {reportOpen && (
        <ReportModal report={report} loading={reportLoading} error={reportError} onClose={() => setReportOpen(false)} />
      )}

      <div className="relative h-full flex flex-col min-h-0">
        <div className="scroll flex-1 min-h-0">
          <div key={trade.id} className="anim-in" style={{ padding: onClose ? "6px 18px 20px" : "22px 22px 20px" }}>
            {/* Sheet grabber */}
            {onClose && (
              <div className="flex justify-center" style={{ paddingBottom: 10 }}>
                <div style={{ width: 38, height: 5, borderRadius: 3, background: "var(--glass-tint-active)" }} />
              </div>
            )}

            {/* ── Hero ── */}
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <div className="flex items-center gap-2 flex-wrap">
                  <h1 style={{ fontFamily: "var(--display)", fontSize: 34, fontWeight: 800, letterSpacing: "-0.03em", lineHeight: 1 }}>
                    {trade.sym}
                  </h1>
                  {trade.isLive && (
                    <span className="pill" style={{ background: "var(--green-glow)", color: "var(--green)", fontSize: 10 }}>
                      LIVE
                    </span>
                  )}
                </div>
                <div style={{ fontSize: 13, color: "var(--text-secondary)", marginTop: 6 }}>
                  {trade.strategy} · {trade.expiry} · {trade.dte} DTE
                </div>
              </div>
              <div className="flex items-start gap-3">
                <div className="text-right">
                  <div className="num" style={{ fontSize: 24, fontWeight: 650, letterSpacing: "-0.01em" }}>
                    ${trade.price}
                  </div>
                  <div className="num" style={{ fontSize: 13, fontWeight: 600, marginTop: 2, color: tickerPct >= 0 ? "var(--green)" : "var(--red)" }}>
                    {tickerPct >= 0 ? "+" : ""}
                    {tickerPct.toFixed(2)}%
                  </div>
                </div>
                {onClose && (
                  <button className="icon-btn" onClick={onClose} aria-label="Close">
                    <IconClose size={16} strokeWidth={2.4} />
                  </button>
                )}
              </div>
            </div>

            {/* Tags */}
            <div className="flex items-center gap-2 flex-wrap" style={{ marginTop: 14 }}>
              <span className="pill" style={{ fontSize: 12, padding: "5px 12px", color, background: tintOf(color) }}>
                {trade.bias === "bull" ? "▲" : trade.bias === "bear" ? "▼" : "◆"} {trade.strategy}
              </span>
              <span className="pill mono" style={{ fontSize: 12, padding: "5px 12px", background: "var(--glass-tint)", color: "var(--text-secondary)" }}>
                {trade.strikes}
              </span>
              {regime && (
                <span
                  className="pill"
                  title={regime.description}
                  style={{ fontSize: 12, padding: "5px 12px", color: regimeColor, background: tintOf(regimeColor) }}
                >
                  {regime.label}
                </span>
              )}
            </div>

            {trade.earningsFlag && (
              <div
                className="flex items-center gap-2"
                style={{
                  marginTop: 12,
                  padding: "10px 12px",
                  borderRadius: 14,
                  fontSize: 12.5,
                  fontWeight: 600,
                  color: "var(--amber)",
                  background: "var(--amber-glow)",
                  border: `1px solid ${tintOf("var(--amber)", 30)}`,
                }}
              >
                <IconWarn size={16} /> Earnings inside the expiry window. Size down or skip.
              </div>
            )}

            {/* Gauges */}
            <div className="grid grid-cols-3 gap-2" style={{ marginTop: 16 }}>
              {[
                { label: "IV Rank", val: trade.ivr, color: ivrColor(trade.ivr) },
                { label: "Win Prob", val: trade.prob, color: "var(--blue)" },
                { label: "Score", val: trade.score, color: "var(--green)" },
              ].map((g) => (
                <div key={g.label} className="tint flex items-center gap-2.5" style={{ padding: 10, borderRadius: 18 }}>
                  <ScoreRing value={g.val} size={44} color={g.color} />
                  <div className="caption" style={{ fontSize: 10, lineHeight: 1.2 }}>{g.label}</div>
                </div>
              ))}
            </div>

            {/* ── Risk / Reward ── */}
            <Group title="Risk / Reward">
              <div className="grid grid-cols-3 gap-2">
                {[
                  { label: "Max Gain", value: `+$${trade.maxGain}`, color: "var(--green)" },
                  { label: "Max Loss", value: `−$${trade.maxLoss}`, color: "var(--red)" },
                  { label: "Risk : Reward", value: `${rr} : 1`, color: "var(--amber)" },
                ].map((b) => (
                  <div key={b.label} className="tint" style={{ padding: "10px 12px", borderRadius: 14 }}>
                    <div className="caption" style={{ fontSize: 10 }}>{b.label}</div>
                    <div className="num" style={{ fontSize: 18, fontWeight: 700, color: b.color, marginTop: 2 }}>
                      {b.value}
                    </div>
                  </div>
                ))}
              </div>
              <div className="flex overflow-hidden" style={{ height: 8, borderRadius: 999, marginTop: 12, gap: 3 }}>
                <div style={{ width: `${lossPct}%`, background: "linear-gradient(90deg, var(--red), color-mix(in srgb, var(--red) 60%, transparent))", borderRadius: 999 }} />
                <div style={{ flex: 1, background: "linear-gradient(90deg, color-mix(in srgb, var(--green) 60%, transparent), var(--green))", borderRadius: 999 }} />
              </div>
              <div className="text-center num" style={{ fontSize: 12, color: "var(--text-secondary)", marginTop: 8 }}>
                Breakeven <span style={{ color: "var(--text-primary)", fontWeight: 600 }}>{trade.be}</span>
              </div>
            </Group>

            {/* ── Greeks ── */}
            <Group title="Position Greeks">
              <div className="grid grid-cols-2 gap-2">
                {[
                  { sym: "Δ", name: "Delta", val: trade.delta.toFixed(3), sub: "Directional", color: Math.abs(trade.delta) > 0.3 ? "var(--amber)" : "var(--text-primary)" },
                  { sym: "Θ", name: "Theta", val: `+$${(trade.theta * 100).toFixed(0)}/d`, sub: "Time decay", color: "var(--green)" },
                  { sym: "ν", name: "Vega", val: trade.vega.toFixed(3), sub: "IV sensitivity", color: "var(--text-primary)" },
                  { sym: "Γ", name: "Gamma", val: trade.gamma.toFixed(4), sub: "Delta change", color: trade.dte < 21 ? "var(--red)" : "var(--text-primary)" },
                  ...(trade.skew != null
                    ? [{
                        sym: "⟋",
                        name: "P/C Skew",
                        val: trade.skew.toFixed(2),
                        sub: "Put IV ÷ call IV",
                        color: trade.skew < 1.25 ? "var(--green)" : trade.skew < 1.5 ? "var(--amber)" : "var(--red)",
                      }]
                    : []),
                ].map((g) => (
                  <div key={g.name} className="tint flex items-center gap-3" style={{ padding: "10px 12px", borderRadius: 14 }}>
                    <div
                      className="grid place-items-center shrink-0"
                      style={{ width: 32, height: 32, borderRadius: 10, background: "var(--glass-tint-active)", fontSize: 16, fontStyle: "italic", color: "var(--text-secondary)" }}
                    >
                      {g.sym}
                    </div>
                    <div className="min-w-0 flex-1">
                      <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>{g.name}</div>
                      <div className="num truncate" style={{ fontSize: 15, fontWeight: 650, color: g.color }}>
                        {g.val}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </Group>

            {/* ── AI thesis ── */}
            <Group
              title={
                <span className="flex items-center gap-2">
                  Trade Thesis
                  {showAiBadge && (
                    <span className="pill" style={{ fontSize: 10, padding: "2px 8px", color: "var(--purple)", background: tintOf("var(--purple)"), textTransform: "none", letterSpacing: 0 }}>
                      <IconSparkle size={11} /> Claude
                    </span>
                  )}
                </span>
              }
            >
              {thesisLoading ? (
                <div className="tint" style={{ padding: 16, borderRadius: 16 }}>
                  {[95, 88, 72].map((w) => (
                    <div key={w} className="skeleton" style={{ width: `${w}%`, height: 10, marginBottom: 9 }} />
                  ))}
                  <div className="flex items-center gap-1.5" style={{ fontSize: 11, color: "var(--purple)", marginTop: 6 }}>
                    <IconSparkle size={12} /> Analyzing…
                  </div>
                </div>
              ) : (
                <div
                  style={{
                    fontSize: 14,
                    lineHeight: 1.65,
                    color: "var(--text-secondary)",
                    padding: "14px 16px",
                    borderRadius: 16,
                    background: showAiBadge
                      ? "linear-gradient(135deg, color-mix(in srgb, var(--purple) 12%, transparent), color-mix(in srgb, var(--blue) 8%, transparent))"
                      : "var(--glass-tint)",
                    border: `1px solid ${showAiBadge ? tintOf("var(--purple)", 25) : "var(--glass-hairline)"}`,
                  }}
                  dangerouslySetInnerHTML={{ __html: displayThesis }}
                />
              )}
            </Group>

            {/* ── Exit / invalidation ── */}
            <Group title="Exit Triggers">
              {thesisLoading ? (
                <div className="flex flex-col gap-2.5">
                  {[80, 70, 75].map((w) => (
                    <div key={w} className="skeleton" style={{ width: `${w}%`, height: 10 }} />
                  ))}
                </div>
              ) : (
                <div className="tint" style={{ borderRadius: 16, overflow: "hidden" }}>
                  {displayInvalidation.map((s, i) => (
                    <Row key={`i${i}`} icon={<IconClose size={13} strokeWidth={2.6} />} color="var(--red)" text={s} />
                  ))}
                  {displayCautions.map((s, i) => (
                    <Row key={`c${i}`} icon={<IconWarn size={13} strokeWidth={2.2} />} color="var(--amber)" text={s} />
                  ))}
                </div>
              )}
            </Group>
          </div>
        </div>

        {/* ── Action bar (floats above content) ── */}
        <div
          className="shrink-0"
          style={{
            padding: onClose ? "10px 16px calc(10px + var(--safe-bottom))" : "12px 16px 16px",
            borderTop: "1px solid var(--glass-hairline)",
          }}
        >
          <div className="flex gap-2">
            <button className="btn btn-primary flex-[2]" onClick={handleSave}>
              {saved ? <IconCheck size={18} strokeWidth={2.6} /> : <IconPlus size={18} strokeWidth={2.4} />}
              {saved ? "Saved" : "Save to Journal"}
            </button>
            <button className="btn btn-glass flex-1" onClick={handleGenerateReport}>
              <IconDoc size={17} /> Brief
            </button>
            <button className="btn btn-danger" onClick={onSkip} aria-label="Skip setup" style={{ padding: "0 14px" }}>
              <IconClose size={17} strokeWidth={2.4} />
            </button>
          </div>
        </div>
      </div>
    </>
  );
}

function Row({ icon, color, text }: { icon: React.ReactNode; color: string; text: string }) {
  return (
    <div className="flex items-start gap-3 hairline-b last:border-b-0" style={{ padding: "11px 14px", fontSize: 13.5, lineHeight: 1.5, color: "var(--text-secondary)" }}>
      <span
        className="grid place-items-center shrink-0"
        style={{ width: 22, height: 22, borderRadius: 999, color, background: tintOf(color, 18), marginTop: -1 }}
      >
        {icon}
      </span>
      <span>{text}</span>
    </div>
  );
}

function Group({ title, children }: { title: React.ReactNode; children: React.ReactNode }) {
  return (
    <section style={{ marginTop: 22 }}>
      <div className="caption" style={{ marginBottom: 9, paddingLeft: 4 }}>{title}</div>
      {children}
    </section>
  );
}
