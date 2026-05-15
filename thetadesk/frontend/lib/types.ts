export type Bias = "bull" | "bear" | "neutral";
export type Verdict = "ENTER" | "PASS" | "WATCH";
export type RegimeKey =
  | "HIGH_VOL_FEAR"
  | "LOW_VOL_GRIND"
  | "TRENDING_BULL"
  | "TRENDING_BEAR"
  | "MEAN_REVERTING"
  | "TRANSITIONAL";

export interface Regime {
  regime:              RegimeKey;
  label:               string;
  color:               "green" | "red" | "amber" | "blue";
  description:         string;
  optimal_strategies:  string[];
  avoid_strategies:    string[];
  ivr:                 number;
  inputs: {
    vix:            number;
    vix3m:          number;
    term_structure: number;
    contango:       boolean;
    price_vs_ma50:  number;
    rv_iv_spread:   number;
  };
}

export interface ReportData {
  headline:         string;
  verdict:          Verdict;
  plain_english:    string;
  why_now:          string;
  the_math:         string;
  regime_context:   string;
  what_kills_it:    string[];
  management_rules: string[];
}

export interface DiscoveredSetup {
  symbol:            string;
  price:             number;
  strategy:          string;
  bias:              Bias;
  short_strike:      number;
  long_strike:       number | null;
  short_call_strike?: number;
  long_call_strike?:  number;
  credit:            number;
  max_gain:          number;
  max_loss:          number;
  prob:              number;
  delta:             number | null;
  theta:             number | null;
  vega:              number | null;
  gamma:             number | null;
  iv:                number | null;
  strikes:           string;
  expiry:            string;
  dte:               number;
  ev:                number;
  kelly:             number;
}
export type RuleStatus = "ok" | "warn" | "fail";
export type FilterType = "ALL" | "BULL" | "BEAR" | "NEUTRAL";

export interface Ticker {
  sym: string;
  price: number;
  pct: number;
  ivr: number;
  trend: Bias;
}

export interface Trade {
  id: number;
  sym: string;
  strategy: string;
  bias: Bias;
  expiry: string;
  dte: number;
  strikes: string;
  credit: number;
  maxLoss: number;
  maxGain: number;
  prob: number;
  ivr: number;
  iv: number;
  delta: number;
  theta: number;
  vega: number;
  gamma: number;
  score: number;
  price: number;
  be: string;
  thesis: string;
  invalidation: string[];
  cautions: string[];
  chart: number[];
  earningsFlag?: boolean;
  skew?: number | null;
  isLive?: boolean;
}

export interface Rule {
  lbl: string;
  status: RuleStatus;
}

export interface JournalEntry {
  sym: string;
  strat: string;
  pnl: number;
  date: string;
  note: string;
}
