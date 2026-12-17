"""How fat are IDX tails? IHSG + 5 stocks compared with a bell curve (Phase 1, step 1f).

    uv run quant-tails           # last 5 years
    uv run quant-tails 10        # last 10 years

Prints the numbers behind docs/research/fat-tails.md: skew and kurtosis, days beyond
3 and 4 standard deviations (real vs bell curve), real vs bell-curve Expected Shortfall,
the VaR 99% backtest (Kupiec) for history and the bell curve, and volatility clustering
(do big days follow big days?).
"""

from __future__ import annotations

import sys

import pandas as pd

from quant.risk import (BENCHMARK, KUPIEC_CRITICAL, backtest_var, daily_returns, es_parametric,
                        expected_shortfall, load_prices, num, tail_stats, volatility)

CODES = [BENCHMARK, "BBCA", "BBRI", "TLKM", "ASII", "ADRO"]


def study(code: str, years: int, engine) -> dict:
    prices, calendar = load_prices(code, years, engine)
    r = daily_returns(prices, calendar)
    t = tail_stats(r)
    hist, bell = backtest_var(r, 0.99, "history"), backtest_var(r, 0.99, "bell")
    return {
        "code": code, "vol": volatility(r)[1], **t,
        "es_ratio": expected_shortfall(r, 0.99) / es_parametric(r, 0.99),
        "hist": hist, "bell": bell,
        # volatility clustering: does a big move (either way) tend to follow a big move?
        "clust_abs": float(r.abs().autocorr(1)),   # size of moves, day after day
        "clust_raw": float(r.autocorr(1)),         # direction of moves, day after day
        "breach_years": pd.Series([d.year for d in hist.breach_dates]).value_counts().sort_index()
        if hist else pd.Series(dtype=int),
    }


def bt(b) -> str:
    if b is None:
        return "—"
    return f"{b.breaches}/{num(b.expected)} {'✓' if b.passed else '✗'}"


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) > 1 or (args and not args[0].isdigit()):
        print("usage: uv run quant-tails [YEARS]", file=sys.stderr)
        return 2
    years = int(args[0]) if args else 5

    from quant import db

    engine = db.engine()
    rows = [study(c, years, engine) for c in CODES]

    print(f"HOW FAT ARE IDX TAILS?  last {years} years · bell curve = normal distribution\n")
    print(f"{'':<6}{'vol/yr':>7}{'skew':>7}{'kurt':>7}  {'>3σ real/bell':>14}  {'>4σ real/bell':>14}"
          f"{'worst σ':>9}{'ES99 ×bell':>11}")
    for s in rows:
        print(f"{s['code']:<6}{num(s['vol'] * 100):>6}%{num(s['skew'], 2):>7}{num(s['kurtosis'], 1):>7}"
              f"  {s['beyond_3']:>6} / {num(s['bell_3']):>5}  {s['beyond_4']:>6} / {num(s['bell_4']):>5}"
              f"{num(s['worst_sigma'], 1):>9}{num(s['es_ratio'], 2):>10}×")

    print(f"\nVaR 99% BACKTEST  (each day's VaR from the year before it; breaches / expected; "
          f"✗ = Kupiec LR > {num(KUPIEC_CRITICAL, 2)})")
    print(f"{'':<6}{'history':>14}{'bell curve':>14}")
    for s in rows:
        print(f"{s['code']:<6}{bt(s['hist']):>14}{bt(s['bell']):>14}")

    print("\nVOLATILITY CLUSTERING  (correlation of each day with the day before)")
    print(f"{'':<6}{'size of move':>13}{'direction':>11}   history-VaR breaches per year")
    for s in rows:
        per_year = " ".join(f"{y}:{n}" for y, n in s["breach_years"].items()) or "—"
        print(f"{s['code']:<6}{num(s['clust_abs'], 2):>13}{num(s['clust_raw'], 2):>11}   {per_year}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
