const API_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const MOCK_SCAN = process.env.NEXT_PUBLIC_MOCK_SCAN === "true";

export interface OptionContract {
  ticker: string;
  contract_type: "call" | "put";
  expiration_date: string;
  strike: number;
  dte: number;
  delta: number | null;
  theta: number | null;
  vega: number | null;
  gamma: number | null;
  iv: number | null;
  bid: number | null;
  ask: number | null;
  volume: number | null;
  open_interest: number | null;
  underlying_price: number;
}

export interface ScanResult {
  ticker:             string;
  price:              number;
  change_pct:         number;
  contracts:          OptionContract[];
  discovered_setups?: import("@/lib/types").DiscoveredSetup[];
  sparkline?:         number[];
  ticker_ivr?:        number;
  put_call_skew?:     number | null;
  earnings_flag?:     boolean;
  rv_iv_score_mod?:   number;
}

export interface ThesisResult {
  thesis: string;
  invalidation: string[];
  cautions: string[];
}

export async function fetchThesis(trade: {
  sym: string;
  strategy: string;
  bias: string;
  price: number;
  strikes: string;
  expiry: string;
  dte: number;
  credit: number;
  maxGain: number;
  maxLoss: number;
  prob: number;
  ivr: number;
  iv: number;
  delta: number;
  theta: number;
  vega: number;
  gamma: number;
  be: string;
}): Promise<ThesisResult> {
  const res = await fetch(`${API_URL}/api/thesis`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(trade),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(
      (err as { detail?: string }).detail ?? `HTTP ${res.status}`,
    );
  }
  return res.json() as Promise<ThesisResult>;
}

export interface ScoreBatchInput {
  symbol: string;
  strategy: string;
  delta: number;
  ivr: number;
  prob: number;
  dte: number;
  credit: number;
  maxLoss: number;
  strikes?: string;
  expiry?: string;
}

export interface ScoreResult {
  symbol: string;
  strategy: string;
  score: number;
  bias: "bull" | "bear" | "neutral";
}

export async function fetchScoreBatch(
  setups: ScoreBatchInput[],
): Promise<ScoreResult[]> {
  const res = await fetch(`${API_URL}/api/score-batch`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ setups }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(
      (err as { detail?: string }).detail ?? `HTTP ${res.status}`,
    );
  }
  const data = await res.json();
  return data.scores as ScoreResult[];
}

export async function fetchRegime(symbol: string, currentIv = 0.18): Promise<import("@/lib/types").Regime> {
  const res = await fetch(
    `${API_URL}/api/regime/${symbol}?current_iv=${currentIv}`,
  );
  if (!res.ok) throw new Error(`Regime fetch failed: ${res.status}`);
  return res.json();
}

export async function fetchReport(
  trade: Record<string, unknown>,
  regime?: import("@/lib/types").Regime | null,
  rvIv?: Record<string, unknown> | null,
): Promise<import("@/lib/types").ReportData> {
  const res = await fetch(`${API_URL}/api/report`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ trade, regime: regime ?? null, rv_iv: rvIv ?? null }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error((err as { detail?: string }).detail ?? `HTTP ${res.status}`);
  }
  return res.json();
}

export async function fetchScan(ticker: string): Promise<ScanResult> {
  const url = MOCK_SCAN ? `${API_URL}/api/scan?mock=1` : `${API_URL}/api/scan`;
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ticker }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(
      (err as { detail?: string }).detail ?? `HTTP ${res.status}`,
    );
  }
  return res.json() as Promise<ScanResult>;
}
