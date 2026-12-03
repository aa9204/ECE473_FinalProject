"""Phase 1E: corrected Stage 1 wallet-skill re-estimation."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd

from s31_dynamic_skill import fixed_pre_skill, outcome_available_ts
from markout_inference import add_markouts_versioned, finite_permutation_pvalue


ROOT = Path(__file__).resolve().parents[1]
SIMS = 1000
SEED = 20261203


def average_ranks(values: np.ndarray) -> np.ndarray:
    order = np.argsort(values, kind="mergesort")
    ordered = values[order]
    ranks = np.empty(len(values), dtype=float)
    starts = np.r_[0, np.flatnonzero(ordered[1:] != ordered[:-1]) + 1]
    ends = np.r_[starts[1:], len(values)]
    for start, end in zip(starts, ends):
        ranks[order[start:end]] = (start + 1 + end) / 2
    return ranks


def spearman(x: pd.Series | np.ndarray, y: pd.Series | np.ndarray) -> tuple[float, int]:
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    valid = np.isfinite(x) & np.isfinite(y)
    x, y = x[valid], y[valid]
    if len(x) < 3 or np.unique(x).size < 2 or np.unique(y).size < 2:
        return float("nan"), int(len(x))
    rx, ry = average_ranks(x), average_ranks(y)
    rx -= rx.mean()
    ry -= ry.mean()
    denom = np.sqrt(np.dot(rx, rx) * np.dot(ry, ry))
    return float(np.dot(rx, ry) / denom) if denom else float("nan"), int(len(x))


def normal_one_sided_p(rho: float, n: int) -> float:
    if not np.isfinite(rho) or n < 3:
        return float("nan")
    z = abs(rho) * math.sqrt(max(n - 2, 1) / max(1 - rho * rho, 1e-12))
    p = 0.5 * math.erfc(z / math.sqrt(2))
    return float(p)


def average_by_wallet(
    rows: pd.DataFrame,
    pnl_col: str,
    capital_col: str,
    score_col: str,
    min_markets: int = 3,
) -> pd.DataFrame:
    d = rows.dropna(subset=[pnl_col, capital_col, score_col]).copy()
    d = d[pd.to_numeric(d[capital_col], errors="coerce").gt(0)]
    d["_score"] = pd.to_numeric(d[score_col], errors="coerce")
    g = d.groupby("wallet").agg(
        gross_pnl=(pnl_col, "sum"),
        gross_capital=(capital_col, "sum"),
        n_markets=("condition_id", "nunique"),
        score=("_score", "mean"),
    )
    g = g[g["n_markets"] >= min_markets].copy()
    g["gross_roi"] = g["gross_pnl"] / g["gross_capital"]
    return g


def high_low_gap(wallets: pd.DataFrame) -> float:
    d = wallets.dropna(subset=["score", "gross_roi"]).copy()
    if len(d) < 3 or d["score"].nunique() < 3:
        return float("nan")
    labels = pd.qcut(d["score"].rank(method="first"), 3,
                     labels=["low", "mid", "high"]).astype(str)
    d["tercile"] = labels
    high = d.loc[d["tercile"].eq("high"), "gross_roi"]
    low = d.loc[d["tercile"].eq("low"), "gross_roi"]
    return float(high.mean() - low.mean()) if len(high) and len(low) else float("nan")


def event_block_persistence(
    rows: pd.DataFrame,
    score_col: str,
    pnl_col: str,
    capital_col: str,
    min_markets: int = 3,
    n_boot: int = 500,
    seed: int = SEED,
) -> dict:
    event_col = "event_slug" if "event_slug" in rows else "condition_id"
    d = rows.copy()
    d["event_slug"] = d[event_col].fillna(d["condition_id"]).astype(str)
    wallet = average_by_wallet(d, pnl_col, capital_col, score_col, min_markets)
    rho, n = spearman(wallet["score"], wallet["gross_roi"])
    gap = high_low_gap(wallet)
    events = d["event_slug"].dropna().astype(str).unique()
    if len(events) == 0:
        return {
            "rho": float("nan"), "rho_n": 0, "rho_one_sided_p": float("nan"),
            "rho_ci_low": float("nan"), "rho_ci_high": float("nan"),
            "gap": gap, "gap_ci_low": float("nan"), "gap_ci_high": float("nan"),
            "wallets": len(wallet), "events": 0, "rho_boot_draws": 0,
            "gap_boot_draws": 0,
        }
    rng = np.random.default_rng(seed)
    rho_draws, gap_draws = [], []
    for _ in range(n_boot):
        chosen = rng.choice(events, size=len(events), replace=True)
        pieces = [d[d["event_slug"].eq(event)] for event in chosen]
        draw = pd.concat(pieces, ignore_index=True)
        w = average_by_wallet(draw, pnl_col, capital_col, score_col, min_markets)
        r, _ = spearman(w["score"], w["gross_roi"])
        g = high_low_gap(w)
        if np.isfinite(r):
            rho_draws.append(r)
        if np.isfinite(g):
            gap_draws.append(g)
    def ci(values):
        if not values:
            return (float("nan"), float("nan"))
        return (float(np.quantile(values, 0.025)),
                float(np.quantile(values, 0.975)))
    rho_ci = ci(rho_draws)
    gap_ci = ci(gap_draws)
    rank_perm_p = finite_label_permutation_pvalue(
        wallet["score"].to_numpy(float),
        wallet["gross_roi"].to_numpy(float),
        n_sims=SIMS,
        seed=seed,
    )
    return {
        "rho": rho,
        "rho_n": n,
        "rho_one_sided_p": normal_one_sided_p(rho, n),
        "rho_ci_low": rho_ci[0],
        "rho_ci_high": rho_ci[1],
        "gap": gap,
        "gap_ci_low": gap_ci[0],
        "gap_ci_high": gap_ci[1],
        "wallets": len(wallet),
        "events": int(d["event_slug"].nunique()),
        "rho_boot_draws": len(rho_draws),
        "gap_boot_draws": len(gap_draws),
        "rank_label_permutation_p": rank_perm_p,
    }


def finite_label_permutation_pvalue(
    scores: np.ndarray,
    outcomes: np.ndarray,
    n_sims: int = SIMS,
    seed: int = SEED,
) -> float:
    scores = np.asarray(scores, dtype=float)
    outcomes = np.asarray(outcomes, dtype=float)
    valid = np.isfinite(scores) & np.isfinite(outcomes)
    scores, outcomes = scores[valid], outcomes[valid]
    observed, _ = spearman(scores, outcomes)
    if not np.isfinite(observed):
        return float("nan")
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(n_sims):
        permuted = rng.permutation(scores)
        r, _ = spearman(permuted, outcomes)
        if np.isfinite(r):
            draws.append(r)
    exceeds = sum(r >= observed for r in draws)
    return float((1 + exceeds) / (len(draws) + 1))


def corrected_eligible_positions(markets: pd.DataFrame,
                                 positions: pd.DataFrame) -> pd.DataFrame:
    d = positions.copy()
    d["gross_pnl"] = pd.to_numeric(d.get("gross_pnl", d["pnl"]), errors="coerce")
    d["gross_capital"] = pd.to_numeric(
        d.get("gross_capital", d["capital"]), errors="coerce"
    )
    d["gross_roi"] = d["gross_pnl"] / d["gross_capital"]
    if "complete" in d:
        d = d[d["complete"].astype(bool)]
    elif "accounting_complete" in d:
        d = d[d["accounting_complete"].eq(1)]
    d = d[d["gross_capital"].gt(0)].copy()
    keep = markets[["condition_id", "event_slug"]].copy() if "event_slug" in markets else markets[["condition_id"]].copy()
    return d.merge(keep, on="condition_id", how="left")


def empirical_bayes_fixed(
    estimation_positions: pd.DataFrame,
    test_positions: pd.DataFrame,
    min_est: int = 5,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    est = estimation_positions.dropna(subset=["gross_roi", "gross_capital"]).copy()
    g = est.groupby("wallet").agg(
        n=("condition_id", "nunique"),
        mean=("gross_roi", "mean"),
        variance=("gross_roi", "var"),
    )
    g = g[g["n"] >= min_est].copy()
    g["sampling_variance"] = g["variance"].fillna(0.0) / g["n"]
    if g.empty:
        return pd.DataFrame(), pd.DataFrame()
    mu = float(g["mean"].mean())
    observed = float(g["mean"].var(ddof=1)) if len(g) > 1 else 0.0
    tau2 = max(0.0, observed - float(g["sampling_variance"].mean()))
    reliability = tau2 / (tau2 + g["sampling_variance"]) if tau2 > 0 else 0
    g["score"] = mu + reliability * (g["mean"] - mu)
    test = test_positions.merge(g[["score"]], left_on="wallet", right_index=True, how="inner")
    return g.reset_index(), test


def fixed_split_q1(
    markets: pd.DataFrame,
    positions: pd.DataFrame,
    quantile: float,
) -> dict:
    d = corrected_eligible_positions(markets, positions)
    cut = markets["resolution_ts"].quantile(quantile)
    est_ids = set(markets.loc[markets["resolution_ts"] <= cut, "condition_id"])
    test_ids = set(markets.loc[markets["resolution_ts"] > cut, "condition_id"])
    est_rows = d[d["condition_id"].isin(est_ids)]
    test_rows = d[d["condition_id"].isin(test_ids)]
    est, test = empirical_bayes_fixed(est_rows, test_rows)
    if est.empty or test.empty:
        return {"rho": float("nan"), "gap": float("nan"), "wallets": 0,
                "events": int(d["event_slug"].nunique())}
    result = event_block_persistence(
        test.rename(columns={"gross_roi": "_unused"}),
        "score", "gross_pnl", "gross_capital", min_markets=3,
    )
    return result


def load_corrected(markets_path: Path, data_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    markets = pd.read_csv(markets_path)
    if "event_slug" not in markets:
        markets["event_slug"] = markets["condition_id"].astype(str)
    positions = pd.read_csv(data_dir / "positions.csv.gz")
    return markets, positions


def make_comparison_table() -> pd.DataFrame:
    rows = [
        {"test": "US Q1 EB", "original": "-0.028 rho; -0.017 gap",
         "corrected": "-0.042 fixed rho (not estimable high-low? fixed gap +0.445); -0.082 rolling rho",
         "coverage": "702 fixed wallets; 1,315 rolling wallets",
         "conclusion": "No positive corrected conclusion",
         "specification": "historical / post hoc"},
        {"test": "Non-US Q1 EB", "original": "0.509 rho; 0.398 gap",
         "corrected": "0.348 fixed rho; 0.372 gap; 0.020 rolling rho",
         "coverage": "448 fixed wallets; 1,057 rolling wallets",
         "conclusion": "Fixed corrected persistence remains positive",
         "specification": "historical / post hoc"},
        {"test": "GE raw Q1", "original": "0.358 rho; 0.015 gap",
         "corrected": "0.117 fixed-pre-period rho; 0.059 gap",
         "coverage": "100 fixed-pre wallets",
         "conclusion": "Corrected fixed-pre evidence weakened and inconclusive",
         "specification": "historical preregistered"},
        {"test": "GE EB Q1", "original": "0.091 rho; -0.009 gap",
         "corrected": "0.123 rolling gross rho",
         "coverage": "175 rolling wallets",
         "conclusion": "No preregistered positive conclusion established",
         "specification": "historical / post hoc"},
    ]
    return pd.DataFrame(rows)


def main() -> None:
    out = ROOT / "output" / "phase1e"
    out.mkdir(parents=True, exist_ok=True)
    corrected = ROOT / "data" / "processed" / "corrected" / "phase1b.v1"
    interim = ROOT / "data" / "interim"

    samples = {}
    for name, suffix, market_file in (
        ("US", "us", "markets.csv"),
        ("Non-US", "nonus", "markets_nonus.csv"),
        ("GE", "ge", "markets_ge.csv"),
    ):
        markets, positions = load_corrected(interim / market_file, corrected / suffix)
        samples[name] = (markets, positions)

    pre_markets, pre_positions = load_corrected(
        interim / "markets_pre.csv", corrected / "pre"
    )
    fixed = fixed_pre_skill(pre_positions, pre_markets, min_markets=5)
    fixed.to_csv(out / "fixed_pre_phase1e_scores.csv")

    summary_rows = []
    # Fixed split specifications: corrected gross position accounting.
    for name, quantile in (("US", 0.5), ("Non-US", 0.4)):
        markets, positions = samples[name]
        r = fixed_split_q1(markets, positions, quantile)
        summary_rows.append({"sample": name, "specification": "fixed_resolution_split_gross",
                             **r})

    # Fixed pre-period specification in GE.
    ge_markets, ge_positions = samples["GE"]
    ge = corrected_eligible_positions(ge_markets, ge_positions)
    ge = ge.merge(
        fixed[["eb_skill"]].rename(columns={"eb_skill": "score"}),
        left_on="wallet", right_index=True, how="inner",
    )
    if not ge.empty:
        r = event_block_persistence(
            ge, "score", "gross_pnl", "gross_capital", min_markets=3,
        )
        summary_rows.append({"sample": "GE", "specification": "fixed_pre_period_gross",
                             **r})

    # Rolling point-in-time entry score, using the exact entry timestamp join.
    rolling_results = []
    a1b_rows = []
    for name, suffix in (("US", "us"), ("Non-US", "non_us"), ("GE", "ge")):
        rolling_path = ROOT / "output" / "phase1c" / f"{suffix}_rolling_skill_point_in_time_v2.csv"
        if not rolling_path.exists():
            continue
        rolling = pd.read_csv(rolling_path, dtype={"wallet": str})
        markets, positions = samples[name]
        d = corrected_eligible_positions(markets, positions)
        d = d.merge(
            rolling[["wallet", "timestamp", "n_markets", "eb_skill"]].rename(
                columns={"timestamp": "entry_ts", "n_markets": "rolling_n_markets",
                         "eb_skill": "score"}
            ),
            on=["wallet", "entry_ts"], how="inner",
        )
        d = d[d["rolling_n_markets"].ge(3)]
        r = event_block_persistence(d, "score", "gross_pnl", "gross_capital",
                                    min_markets=3)
        rolling_results.append({"sample": name,
                                "specification": "rolling_point_in_time_gross",
                                **r})
        summary_rows.append(rolling_results[-1])

        valid_score = d.dropna(subset=["score", "entry_life"])
        if len(valid_score) and valid_score["score"].nunique() >= 3:
            label = pd.qcut(valid_score["score"].rank(method="first"), 3,
                            labels=["low", "mid", "high"]).astype(str)
            valid_score = valid_score.assign(skill_tercile=label)
            hi = valid_score.loc[valid_score["skill_tercile"].eq("high")]
            lo = valid_score.loc[valid_score["skill_tercile"].eq("low")]
            a1b_rows.append({
                "sample": name,
                "test": "A1 entry timing",
                "high_mean_entry_life": float(hi["entry_life"].mean()),
                "low_mean_entry_life": float(lo["entry_life"].mean()),
                "high_low_entry_life": float(hi["entry_life"].mean() - lo["entry_life"].mean()),
                "events": int(valid_score["event_slug"].nunique()),
                "positions": len(valid_score),
            })
            concentration_col = "build_quantity" if "build_quantity" in valid_score else "build_hhi"
            a1b_rows.append({
                "sample": name,
                "test": "B corrected concentration",
                "high_mean": float(hi[concentration_col].mean()),
                "low_mean": float(lo[concentration_col].mean()),
                "high_low": float(hi[concentration_col].mean() - lo[concentration_col].mean()),
                "events": int(valid_score["event_slug"].nunique()),
                "positions": len(valid_score),
                "measure": concentration_col,
            })

        style_path = ROOT / "output" / "phase1c" / f"{suffix}_rolling_style_skill.csv"
        if style_path.exists():
            style = pd.read_csv(style_path, dtype={"wallet": str})
            d_style = corrected_eligible_positions(markets, positions)
            d_style = d_style.merge(
                style[["wallet", "timestamp", "style_n_markets",
                       "style_adjusted_eb_skill"]].rename(
                    columns={"timestamp": "entry_ts",
                             "style_n_markets": "rolling_n_markets",
                             "style_adjusted_eb_skill": "score"}
                ),
                on=["wallet", "entry_ts"], how="inner",
            )
            d_style = d_style[d_style["rolling_n_markets"].ge(3)]
            r_style = event_block_persistence(
                d_style, "score", "gross_pnl", "gross_capital",
                min_markets=3,
            )
            summary_rows.append({
                "sample": name,
                "specification": "rolling_entry_price_style_adjusted",
                **r_style,
            })

    pd.DataFrame(summary_rows).to_csv(out / "table_1e_stage1_persistence.csv", index=False)
    pd.DataFrame(a1b_rows).to_csv(out / "table_1e_a1_b.csv", index=False)
    make_comparison_table().to_csv(out / "table_1e_historical_comparison.csv", index=False)

    # Markout-based C24h diagnostic using transaction prices only.
    c24_rows = []
    for name, suffix in (("US", "us"), ("Non-US", "nonus"), ("GE", "ge")):
        markets, _ = samples[name]
        ex = pd.read_csv(corrected / suffix / "executions.csv.gz",
                         dtype={"wallet": str, "condition_id": str})
        ex = ex[ex["role"].eq("taker")].copy()
        if "self_trade" in ex:
            ex = ex[ex["self_trade"].eq(0)].copy()
        market_keep = ["condition_id", "winning_index", "resolution_ts", "event_slug"]
        if "closed_ts" in markets:
            market_keep.append("closed_ts")
        ex = ex.merge(markets[market_keep], on="condition_id", how="inner")
        ex["outcome0"] = ex["winning_index"].eq(0).astype(int)
        ref = ex.rename(columns={"timestamp": "t", "p0": "p"})[
            ["condition_id", "t", "p"]
        ]
        marked = add_markouts_versioned(ex, ref, [24], {24: 2 * 3600},
                                       transaction_price_source=True)
        rolling_file = ROOT / "output" / "phase1c" / f"{'non_us' if name == 'Non-US' else name.lower()}_rolling_skill_point_in_time_v2.csv"
        if rolling_file.exists():
            rolling = pd.read_csv(rolling_file, dtype={"wallet": str})
            marked = marked.merge(
                rolling[["wallet", "timestamp", "eb_skill"]],
                on=["wallet", "timestamp"], how="left",
            )
        valid = marked.dropna(subset=["markout_24h", "eb_skill"])
        if len(valid) and valid["eb_skill"].nunique() >= 3:
            labels = pd.qcut(valid["eb_skill"].rank(method="first"), 3,
                             labels=["low", "mid", "high"]).astype(str)
            valid = valid.assign(tercile=labels)
            hi = valid.loc[valid["tercile"].eq("high"), "markout_24h"]
            lo = valid.loc[valid["tercile"].eq("low"), "markout_24h"]
            c24_rows.append({
                "sample": name,
                "eligible_executions": len(valid),
                "markets": valid["condition_id"].nunique(),
                "events": valid["event_slug"].nunique(),
                "high_markout_24h": float(hi.mean()),
                "low_markout_24h": float(lo.mean()),
                "high_low_markout_24h": float(hi.mean() - lo.mean()),
            })
    pd.DataFrame(c24_rows).to_csv(out / "table_1e_c24h_markouts.csv", index=False)

    # Presentation-ready figures.
    try:
        import matplotlib.pyplot as plt

        p = pd.DataFrame(summary_rows)
        p = p[p["rho"].notna()]
        fig, ax = plt.subplots(figsize=(8, 4.5))
        ax.barh(p["sample"] + " / " + p["specification"],
                p["rho"], xerr=np.vstack([
                    p["rho"] - p["rho_ci_low"],
                    p["rho_ci_high"] - p["rho"],
                ]),
                color=["#2f81f7"] * len(p), alpha=0.85)
        ax.axvline(0, color="black", linewidth=1)
        ax.set_xlabel("Spearman rho")
        ax.set_title("Phase 1E corrected out-of-sample skill persistence")
        fig.tight_layout()
        fig.savefig(out / "phase1e_persistence.png", dpi=180)
        plt.close(fig)
    except Exception as exc:
        (out / "figure_notice.txt").write_text(
            f"Figure generation unavailable: {type(exc).__name__}: {exc}\n"
        )

    print(pd.DataFrame(summary_rows).to_string(index=False))
    print(f"Wrote Phase 1E tables and figures to {out}")


if __name__ == "__main__":
    main()
