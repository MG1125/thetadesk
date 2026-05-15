import type { Trade, Bias, DiscoveredSetup } from "./types";
import type { OptionContract, ScanResult } from "./api";

// ── helpers ─────────────────────────────────────────────────────────────────

function fmtExp(isoDate: string): string {
  // "2025-06-20" → "Jun 20"  (treat as noon UTC to avoid timezone flips)
  return new Date(`${isoDate}T12:00:00Z`).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  });
}

function mid(c: OptionContract): number {
  if (c.bid !== null && c.ask !== null) return (c.bid + c.ask) / 2;
  return c.bid ?? c.ask ?? 0;
}

function probOtm(delta: number | null): number {
  // |delta| is a rough proxy for prob-ITM; 1 - |delta| ≈ prob-OTM
  return Math.round((1 - Math.abs(delta ?? 0.2)) * 100);
}

function score(c: OptionContract, pOtm: number): number {
  const ivScore  = Math.min((c.iv ?? 0.2) * 150, 35);
  const dteScore = c.dte >= 30 && c.dte <= 45 ? 25 : 15;
  const oiScore  = (c.open_interest ?? 0) > 500 ? 20 : 8;
  const pScore   = pOtm * 0.2;
  return Math.min(Math.round(ivScore + dteScore + oiScore + pScore), 99);
}

function thesis(ticker: string, c: OptionContract, pOtm: number): string {
  const dir  = c.contract_type === "put" ? "put" : "call";
  const ivPct = Math.round((c.iv ?? 0) * 100);
  const oi   = (c.open_interest ?? 0).toLocaleString();
  const vol  = (c.volume ?? 0).toLocaleString();
  return (
    `<strong>${ticker} $${c.strike} ${dir} — ${c.dte} DTE</strong>. ` +
    `IV ${ivPct}%, ${pOtm}% probability expiring OTM. ` +
    `Bid $${c.bid?.toFixed(2)} / Ask $${c.ask?.toFixed(2)}. ` +
    `Open interest: ${oi}. Volume today: ${vol}.`
  );
}

function invalidation(ticker: string, c: OptionContract): string[] {
  const isPut = c.contract_type === "put";
  return [
    isPut
      ? `${ticker} closes below $${c.strike} (strike breached)`
      : `${ticker} closes above $${c.strike} (strike breached)`,
    "Implied volatility spikes >20% without directional move",
    "Broad market gap exceeding 2% in adverse direction",
  ];
}

function cautions(c: OptionContract): string[] {
  const warns: string[] = [];
  if (c.dte <= 30)
    warns.push(`${c.dte} DTE — elevated gamma, monitor daily`);
  if ((c.open_interest ?? 0) < 200)
    warns.push("Low open interest — verify liquidity before entry");
  warns.push("Confirm no earnings announcement within the expiry window");
  return warns;
}

// ── main transform ───────────────────────────────────────────────────────────

export function contractsToTrades(scan: ScanResult): Trade[] {
  const { ticker, price, contracts } = scan;

  // Bull setups: OTM puts, delta roughly –0.10 to –0.35
  const puts = contracts
    .filter(
      (c) =>
        c.contract_type === "put" &&
        c.delta !== null &&
        c.delta >= -0.35 &&
        c.delta <= -0.10 &&
        c.bid !== null &&
        c.bid > 0.05,
    )
    .sort((a, b) => (b.delta ?? 0) - (a.delta ?? 0)) // least OTM first
    .slice(0, 5);

  // Bear setups: OTM calls, delta roughly 0.10 to 0.35
  const calls = contracts
    .filter(
      (c) =>
        c.contract_type === "call" &&
        c.delta !== null &&
        c.delta >= 0.10 &&
        c.delta <= 0.35 &&
        c.bid !== null &&
        c.bid > 0.05,
    )
    .sort((a, b) => (a.delta ?? 0) - (b.delta ?? 0)) // least OTM first
    .slice(0, 3);

  const trades: Trade[] = [];
  let id = 1;

  for (const c of [...puts, ...calls]) {
    const isPut   = c.contract_type === "put";
    const credit  = parseFloat(mid(c).toFixed(2));
    const maxGain = Math.round(credit * 100);
    // CSP max loss = (strike – credit) × 100; short call = approximation
    const maxLoss = isPut
      ? Math.round((c.strike - credit) * 100)
      : Math.round((c.strike + credit) * 100); // arbitrary ceiling for display
    const bias: Bias   = isPut ? "bull" : "bear";
    const pOtm         = probOtm(c.delta);
    const ivPct        = Math.round((c.iv ?? 0) * 100);
    const breakeven    = isPut
      ? `$${(c.strike - credit).toFixed(2)}`
      : `$${(c.strike + credit).toFixed(2)}`;

    trades.push({
      id:           id++,
      sym:          ticker,
      strategy:     isPut ? "Short Put" : "Short Call",
      bias,
      expiry:       fmtExp(c.expiration_date),
      dte:          c.dte,
      strikes:      `$${c.strike}`,
      credit,
      maxLoss,
      maxGain,
      prob:         pOtm,
      ivr:          ivPct,
      iv:           c.iv ?? 0,
      delta:        c.delta ?? 0,
      theta:        c.theta ?? 0,
      vega:         c.vega ?? 0,
      gamma:        c.gamma ?? 0,
      score:        score(c, pOtm),
      price,
      be:           breakeven,
      thesis:       thesis(ticker, c, pOtm),
      invalidation: invalidation(ticker, c),
      cautions:     cautions(c),
      chart:        [], // sparkline data added in a future step
      isLive:       true,
    });
  }

  return trades;
}

// ── Discovered setups → Trade ────────────────────────────────────────────────

interface DiscoveredOpts {
  tickerIvr?:    number;
  sparkline?:    number[];
  earningsFlag?: boolean;
  skew?:         number | null;
}

export function discoveredToTrades(
  setups: DiscoveredSetup[],
  price: number,
  changePct: number,
  opts?: DiscoveredOpts,
): Trade[] {
  return setups.map((s, i) => {
    const isPut     = s.bias === "bull";
    const isBear    = s.bias === "bear";
    const isNeutral = s.bias === "neutral";

    let breakeven: string;
    if (isPut && s.short_strike != null) {
      breakeven = `$${(s.short_strike - s.credit).toFixed(2)}`;
    } else if (isBear && s.short_strike != null) {
      breakeven = `$${(s.short_strike + s.credit).toFixed(2)}`;
    } else if (isNeutral && s.short_strike != null && s.short_call_strike != null) {
      breakeven = `$${(s.short_strike - s.credit).toFixed(2)} – $${(s.short_call_strike + s.credit).toFixed(2)}`;
    } else {
      breakeven = "n/a";
    }

    const ivPct        = Math.round((s.iv ?? 0) * 100);
    const ivr          = opts?.tickerIvr ?? ivPct;
    const earningsFlag = opts?.earningsFlag ?? false;

    const cautions = [
      `${s.dte} DTE — ${s.dte < 30 ? "elevated gamma, monitor daily" : "standard theta decay profile"}`,
      earningsFlag
        ? `⚠ Earnings detected within the expiry window — consider avoiding or sizing down`
        : `Confirm no earnings announcement within the expiry window`,
    ];

    return {
      id:           i + 1,
      sym:          s.symbol,
      strategy:     s.strategy,
      bias:         s.bias,
      expiry:       fmtExp(s.expiry),
      dte:          s.dte,
      strikes:      s.strikes,
      credit:       s.credit,
      maxLoss:      s.max_loss,
      maxGain:      s.max_gain,
      prob:         s.prob,
      ivr,
      iv:           s.iv ?? 0,
      delta:        s.delta ?? 0,
      theta:        s.theta ?? 0,
      vega:         s.vega ?? 0,
      gamma:        s.gamma ?? 0,
      score:        Math.min(Math.round(s.ev * 200 + 50), 99),
      price,
      be:           breakeven,
      thesis:       `${s.strategy} on ${s.symbol} — ${s.prob}% probability OTM at expiry. Collecting $${Math.round(s.credit * 100)}, max risk $${s.max_loss}.`,
      invalidation: [
        `${s.symbol} moves adversely through the short strike ($${s.short_strike})`,
        `IV spikes more than 20% without a directional catalyst`,
        `Broad market gap exceeding 2% in adverse direction`,
      ],
      cautions,
      chart:        opts?.sparkline ?? [],
      earningsFlag,
      skew:         opts?.skew ?? null,
      isLive:       true,
    };
  });
}
