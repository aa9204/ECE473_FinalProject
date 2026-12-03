"""Build the standalone interactive 'Catch Me If You Can: The Ghost vs. The Hunter' HTML game.

Reuses existing Phase 1B/1C/1E and adversarial preflight/tradeoff components:
- Real anonymized Non-US wallet histories from output/adversarial/preflight/table_wallet_case_studies.csv
  (selected strictly using historical information prior to cutoff_ts).
- Point-in-time cross-sectional thresholds (p80, p90, p95) and empirical-Bayes priors (mu_k, tau2_k)
  computed from the full Non-US + pre-period cohort using prepare_eligible_positions and fit_prior.
- Mechanical Ghost rotation strategies from src/adversarial_detector_tradeoff.py:
  _simulate_entered_rotation, _simulate_resolved_rotation, _simulate_score_triggered_rotation.

Outputs:
- output/adversarial/game/catch_me_if_you_can.html (self-contained interactive game)
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from adversarial_detector_tradeoff import (  # noqa: E402
    MIN_KS,
    NEAR_ZERO_SD,
    _simulate_entered_rotation,
    _simulate_resolved_rotation,
    _simulate_score_triggered_rotation,
)
from adversarial_preflight import prepare_eligible_positions  # noqa: E402
from s31_dynamic_skill import fit_prior  # noqa: E402
from s34_phase1e_estimator_robustness import original_roi_tstat  # noqa: E402


# Six 100%-complete Non-US wallets from Pairs 4, 5, 6 (shuffled order for Blind Challenge Mode)
SELECTED_SUBJECTS: list[dict[str, Any]] = [
    {
        "subject_id": "subject_1",
        "codename": "Subject Alpha",
        "wallet": "0xd25b8718f61fb64a754356ad8cf16b5579f59f3d",
        "pair_id": 4,
        "true_group": "high_roi_t",
        "blurb": "34 markets · high-frequency, large-capital trader",
    },
    {
        "subject_id": "subject_2",
        "codename": "Subject Beta",
        "wallet": "0xe0dcc05376176f9f9e5160b9aae6f51e2ca93944",
        "pair_id": 6,
        "true_group": "matched_ordinary",
        "blurb": "15 markets · matched ordinary trader (EB-sensitive late)",
    },
    {
        "subject_id": "subject_3",
        "codename": "Subject Gamma",
        "wallet": "0x01ed5c64d1d8905afd7917d75a5652665f5cca5f",
        "pair_id": 6,
        "true_group": "high_roi_t",
        "blurb": "16 markets · high ROI_t, missed by EB detector",
    },
    {
        "subject_id": "subject_4",
        "codename": "Subject Delta",
        "wallet": "0x4a57e2255ea1a7519d240b76a653c50d308a14a1",
        "pair_id": 4,
        "true_group": "matched_ordinary",
        "blurb": "6 markets · matched ordinary trader",
    },
    {
        "subject_id": "subject_5",
        "codename": "Subject Epsilon",
        "wallet": "0x2c45f2be0c74bf01580a4b558bb26979d6e64790",
        "pair_id": 5,
        "true_group": "high_roi_t",
        "blurb": "22 markets · steady small-margin high-ROI_t trader",
    },
    {
        "subject_id": "subject_6",
        "codename": "Subject Zeta",
        "wallet": "0x0f607897e7a3e05ae15e7a99e57856454d17026a",
        "pair_id": 5,
        "true_group": "matched_ordinary",
        "blurb": "53 markets · high-activity matched ordinary trader",
    },
]


def compute_pit_thresholds_for_timestamps(
    pos_elig: pd.DataFrame,
    prior_elig: pd.DataFrame,
    query_timestamps: np.ndarray,
    min_ks: tuple[int, ...] = MIN_KS,
) -> tuple[list[float], dict[str, dict[str, list[dict[str, Any]]]]]:
    """Compute cross-sectional PIT thresholds (p80, p90, p95) and EB priors at query timestamps.

    Strictly uses outcomes with outcome_available_ts < t (no future information).
    """
    distinct_avail = np.sort(
        np.unique(
            np.concatenate([
                pos_elig["outcome_available_ts"].to_numpy(float),
                prior_elig["outcome_available_ts"].to_numpy(float),
            ])
        )
    )
    # Map each query timestamp t to latest outcome_available_ts strictly < t
    needed_keys: set[float] = set()
    for ts in np.unique(query_timestamps):
        idx = int(np.searchsorted(distinct_avail, float(ts), side="left"))
        key = float(distinct_avail[idx - 1]) if idx > 0 else float("-inf")
        needed_keys.add(key)

    sorted_keys = sorted(needed_keys)
    # Build state table keyed by key_ts (or -1e18 for -inf)
    # Also return distinct_avail for reference
    states_by_k: dict[str, list[dict[str, Any]]] = {str(k): [] for k in min_ks}

    pos_avail = pos_elig["outcome_available_ts"].to_numpy(float)
    prior_avail = prior_elig["outcome_available_ts"].to_numpy(float)

    for key in sorted_keys:
        if key == float("-inf"):
            for k in min_ks:
                states_by_k[str(k)].append({
                    "state_ts": None,
                    "n_elig": 0,
                    "mu": None,
                    "tau2": 0.0,
                    "roi_t": {"p80": None, "p90": None, "p95": None},
                    "eb_skill": {"p80": None, "p90": None, "p95": None},
                    "raw_mean_roi": {"p80": None, "p90": None, "p95": None},
                })
            continue

        sub = pos_elig[pos_avail <= key]
        g = sub.groupby("wallet", sort=False).agg(
            n_markets=("condition_id", "nunique"),
            raw_mean_roi=("gross_roi", "mean"),
            roi_variance=("gross_roi", "var"),
        )
        g["roi_variance"] = g["roi_variance"].fillna(0.0).clip(lower=0.0)
        g["sampling_variance"] = g["roi_variance"] / g["n_markets"]
        sd = np.sqrt(g["roi_variance"].to_numpy(float))
        valid_t = sd > NEAR_ZERO_SD
        roi_t_arr = np.full(len(g), np.nan)
        roi_t_arr[valid_t] = (
            g["raw_mean_roi"].to_numpy(float)[valid_t]
            / (sd[valid_t] / np.sqrt(g["n_markets"].to_numpy(float)[valid_t]))
        )
        g["roi_t"] = roi_t_arr

        p_sub = prior_elig[prior_avail <= key]
        pg = p_sub.groupby("wallet", sort=False).agg(
            n_markets=("condition_id", "nunique"),
            raw_mean_roi=("gross_roi", "mean"),
            roi_variance=("gross_roi", "var"),
        )
        pg["roi_variance"] = pg["roi_variance"].fillna(0.0).clip(lower=0.0)
        pg["sampling_variance"] = pg["roi_variance"] / pg["n_markets"]

        for k in min_ks:
            gk = g[g["n_markets"] >= k]
            if gk.empty:
                states_by_k[str(k)].append({
                    "state_ts": float(key),
                    "n_elig": 0,
                    "mu": None,
                    "tau2": 0.0,
                    "roi_t": {"p80": None, "p90": None, "p95": None},
                    "eb_skill": {"p80": None, "p90": None, "p95": None},
                    "raw_mean_roi": {"p80": None, "p90": None, "p95": None},
                })
                continue

            # raw_mean_roi quantiles
            rm_vals = gk["raw_mean_roi"].to_numpy(float)
            rm_vals = rm_vals[np.isfinite(rm_vals)]
            rm_q = (
                {
                    "p80": float(np.quantile(rm_vals, 0.80)),
                    "p90": float(np.quantile(rm_vals, 0.90)),
                    "p95": float(np.quantile(rm_vals, 0.95)),
                }
                if len(rm_vals)
                else {"p80": None, "p90": None, "p95": None}
            )

            # roi_t quantiles
            rt_vals = gk["roi_t"].to_numpy(float)
            rt_vals = rt_vals[np.isfinite(rt_vals)]
            rt_q = (
                {
                    "p80": float(np.quantile(rt_vals, 0.80)),
                    "p90": float(np.quantile(rt_vals, 0.90)),
                    "p95": float(np.quantile(rt_vals, 0.95)),
                }
                if len(rt_vals)
                else {"p80": None, "p90": None, "p95": None}
            )

            # eb_skill prior & quantiles
            pgk = pg[pg["n_markets"] >= k]
            mu, tau2 = fit_prior(pgk)
            if np.isfinite(mu):
                if tau2 <= 0 or not np.isfinite(tau2):
                    eb_vals = np.full(len(gk), float(mu), dtype=float)
                else:
                    rel = float(tau2) / (float(tau2) + gk["sampling_variance"].to_numpy(float))
                    eb_vals = float(mu) + rel * (gk["raw_mean_roi"].to_numpy(float) - float(mu))
                eb_vals = eb_vals[np.isfinite(eb_vals)]
                eb_q = (
                    {
                        "p80": float(np.quantile(eb_vals, 0.80)),
                        "p90": float(np.quantile(eb_vals, 0.90)),
                        "p95": float(np.quantile(eb_vals, 0.95)),
                    }
                    if len(eb_vals)
                    else {"p80": None, "p90": None, "p95": None}
                )
            else:
                mu = float("nan")
                tau2 = 0.0
                eb_q = {"p80": None, "p90": None, "p95": None}

            states_by_k[str(k)].append({
                "state_ts": float(key),
                "n_elig": int(len(gk)),
                "mu": float(mu) if np.isfinite(mu) else None,
                "tau2": float(tau2) if np.isfinite(tau2) else 0.0,
                "roi_t": rt_q,
                "eb_skill": eb_q,
                "raw_mean_roi": rm_q,
            })

    return distinct_avail.tolist(), {"states_by_k": states_by_k}


def _assign_entered_rotation(markets_df: pd.DataFrame, k: int, budget: int) -> list[int]:
    """Assign each market (chronological by entry_ts) to an identity in 1..budget.

    Mirrors _simulate_entered_rotation (at most k-1 entered markets per identity),
    wrapping or capping at budget if budget is exhausted.
    """
    cap = max(1, k - 1)
    out = []
    for idx in range(len(markets_df)):
        id_num = min(budget, (idx // cap) + 1)
        out.append(id_num)
    return out


def _assign_resolved_rotation(markets_df: pd.DataFrame, k: int, budget: int) -> list[int]:
    """Mirror _simulate_resolved_rotation: rotate when current ID has >= k-1 resolved markets."""
    current_id = 1
    current_resolved_times: list[float] = []
    out = []
    for row in markets_df.itertuples():
        entry_ts = float(row.entry_ts)
        n_res = sum(1 for t in current_resolved_times if t < entry_ts)
        if n_res >= max(1, k - 1) and current_id < budget:
            current_id += 1
            current_resolved_times = []
        out.append(current_id)
        if np.isfinite(row.outcome_available_ts):
            current_resolved_times.append(float(row.outcome_available_ts))
    return out


def _assign_score_triggered_rotation(
    markets_df: pd.DataFrame,
    k: int,
    budget: int,
    states_list: list[dict[str, Any]],
) -> list[int]:
    """Mirror _simulate_score_triggered_rotation: rotate when current ID crosses n>=k & p90 ROI_t."""
    state_ts_arr = np.array(
        [-1e18 if s["state_ts"] is None else float(s["state_ts"]) for s in states_list],
        dtype=float,
    )
    current_id = 1
    current_positions: list[tuple[float, float]] = []
    out = []
    for row in markets_df.itertuples():
        entry_ts = float(row.entry_ts)
        elig_rois = [r for av, r in current_positions if av < entry_ts]
        if len(elig_rois) >= k and current_id < budget:
            t_val = original_roi_tstat(elig_rois, near_zero=NEAR_ZERO_SD)
            # Latest state_ts < entry_ts
            idx = int(np.searchsorted(state_ts_arr, entry_ts, side="left")) - 1
            idx = max(0, idx)
            thresh = states_list[idx]["roi_t"]["p90"]
            if np.isfinite(t_val) and thresh is not None and t_val >= float(thresh):
                current_id += 1
                current_positions = []
        out.append(current_id)
        if np.isfinite(row.outcome_available_ts) and np.isfinite(row.gross_roi):
            current_positions.append((float(row.outcome_available_ts), float(row.gross_roi)))
    return out


def build_game_payload(
    case_studies_path: Path | None = None,
    positions_nonus_path: Path | None = None,
    markets_nonus_path: Path | None = None,
    positions_pre_path: Path | None = None,
    markets_pre_path: Path | None = None,
) -> dict[str, Any]:
    """Assemble anonymized subject market histories, PIT thresholds, and reference strategies."""
    cs_path = case_studies_path or (ROOT / "output/adversarial/preflight/table_wallet_case_studies.csv")
    pos_path = positions_nonus_path or (ROOT / "data/processed/corrected/phase1b.v1/nonus/positions.csv.gz")
    mkt_path = markets_nonus_path or (ROOT / "data/interim/markets_nonus.csv")
    pr_pos_path = positions_pre_path or (ROOT / "data/processed/corrected/phase1b.v1/pre/positions.csv.gz")
    pr_mkt_path = markets_pre_path or (ROOT / "data/interim/markets_pre.csv")

    cs = pd.read_csv(cs_path)
    pos_nonus = pd.read_csv(pos_path)
    mkts_nonus = pd.read_csv(mkt_path)
    pos_pre = pd.read_csv(pr_pos_path)
    mkts_pre = pd.read_csv(pr_mkt_path)

    pos_elig = prepare_eligible_positions(pos_nonus, mkts_nonus)
    prior_elig = prepare_eligible_positions(pos_pre, mkts_pre)

    selected_wallets = {s["wallet"] for s in SELECTED_SUBJECTS}
    sub_cs = cs[cs["wallet"].isin(selected_wallets)].copy()

    # Collect all query timestamps (market entries + outcome availability) across selected subjects
    q_ts = np.unique(
        np.concatenate([
            pd.to_numeric(sub_cs["position_entry_ts"], errors="coerce").dropna().to_numpy(float),
            pd.to_numeric(sub_cs["outcome_available_ts"], errors="coerce").dropna().to_numpy(float),
            pd.to_numeric(sub_cs["timestamp"], errors="coerce").dropna().to_numpy(float),
        ])
    )
    _, threshold_bundle = compute_pit_thresholds_for_timestamps(pos_elig, prior_elig, q_ts, MIN_KS)
    states_by_k = threshold_bundle["states_by_k"]

    subjects_out = []
    for subj in SELECTED_SUBJECTS:
        w = subj["wallet"]
        w_df = sub_cs[sub_cs["wallet"] == w].copy()
        if w_df.empty:
            raise ValueError(f"Selected wallet {w} not found in {cs_path}")

        # Build coherent market-level table sorted chronologically by entry_ts
        mkts_rows = []
        for cid, mg in w_df.groupby("condition_id", sort=False):
            mg = mg.sort_values("timestamp")
            first_row = mg.iloc[0]
            execs = [
                {
                    "ts": float(r.timestamp),
                    "side": str(r.side),
                    "role": str(r.role),
                    "price": round(float(r.price), 4),
                    "size": round(float(r.size), 2),
                    "usdc": round(float(r.usdc), 2),
                    "action": str(r.position_action),
                }
                for r in mg.itertuples()
            ]
            mkts_rows.append({
                "condition_id": str(cid),
                "market_idx": 0,  # populated after sorting
                "question": str(first_row["question"]) if pd.notna(first_row["question"]) else str(cid)[:16],
                "event_slug": str(first_row["event_slug"]) if pd.notna(first_row["event_slug"]) else "",
                "entry_ts": float(first_row["position_entry_ts"]),
                "exit_ts": float(first_row["position_exit_ts"]),
                "outcome_available_ts": float(first_row["outcome_available_ts"]),
                "entry_price": round(float(first_row["position_entry_price"]), 4),
                "direction": int(first_row["position_direction"]),
                "correct": int(first_row["correct"]),
                "gross_capital": float(first_row["gross_capital"]),
                "gross_pnl": float(first_row["gross_pnl"]),
                "gross_roi": float(first_row["gross_roi"]),
                "n_execs": int(len(execs)),
                "executions": execs,
            })

        mkts_df = pd.DataFrame(mkts_rows).sort_values(["entry_ts", "condition_id"]).reset_index(drop=True)
        mkts_df["market_idx"] = np.arange(1, len(mkts_df) + 1)

        # Precompute reference rotation counts from existing adversarial_detector_tradeoff functions
        ref_rotations = {}
        for k in MIN_KS:
            ref_rotations[str(k)] = {
                "entered_ids_needed": _simulate_entered_rotation(mkts_df, k),
                "resolved_ids_needed": _simulate_resolved_rotation(mkts_df, k),
                "score_triggered_ids_needed": _simulate_score_triggered_rotation(
                    mkts_df,
                    k,
                    np.array(
                        [
                            np.nan if s["roi_t"]["p90"] is None else float(s["roi_t"]["p90"])
                            for s in states_by_k[str(k)]
                        ],
                        dtype=float,
                    ),
                    np.array(
                        [
                            -1e18 if s["state_ts"] is None else float(s["state_ts"])
                            for s in states_by_k[str(k)]
                        ],
                        dtype=float,
                    ),
                ),
            }

        # Clean anonymized market records (no original wallet address anywhere)
        clean_markets = mkts_df.to_dict(orient="records")
        subjects_out.append({
            "subject_id": subj["subject_id"],
            "codename": subj["codename"],
            "blurb": subj["blurb"],
            # Ground truth only revealed in Demo mode or after explicit Reveal in Blind mode
            "ground_truth": {
                "true_group": subj["true_group"],
                "pair_id": subj["pair_id"],
                "anonymized_wallet_tag": f"Non-US-{subj['subject_id'].split('_')[-1].zfill(2)}",
            },
            "summary": {
                "n_markets": int(len(mkts_df)),
                "n_execs": int(mkts_df["n_execs"].sum()),
                "total_capital": float(mkts_df["gross_capital"].sum()),
                "total_pnl": float(mkts_df["gross_pnl"].sum()),
                "first_ts": float(mkts_df["entry_ts"].min()),
                "last_ts": float(mkts_df["outcome_available_ts"].max()),
            },
            "ref_rotations": ref_rotations,
            "markets": clean_markets,
        })

    return {
        "meta": {
            "title": "Catch Me If You Can: The Ghost vs. The Hunter",
            "cohort": "Polymarket Non-US (phase1b.v1, strictly PIT)",
            "estimators": ["roi_t", "eb_skill", "raw_mean_roi"],
            "min_ks": list(MIN_KS),
            "quantiles": ["p80", "p90", "p95"],
            "near_zero_sd": NEAR_ZERO_SD,
        },
        "states_by_k": states_by_k,
        "subjects": subjects_out,
    }


def render_html(payload: dict[str, Any], template_path: Path, out_path: Path) -> Path:
    """Inject JSON payload into standalone HTML template and write to out_path."""
    html = template_path.read_text(encoding="utf-8")
    payload_json = json.dumps(payload, separators=(",", ":"))
    marker = "/*__GAME_DATA_JSON__*/"
    if marker not in html:
        raise ValueError(f"Template {template_path} missing marker {marker}")
    rendered = html.replace(marker, payload_json, 1)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(rendered, encoding="utf-8")
    return out_path


def main() -> None:
    use_v2 = "--v2" in sys.argv
    if use_v2:
        template_path = ROOT / "src" / "catch_me_template_v2.html"
        out_path = ROOT / "output" / "adversarial" / "game" / "catch_me_if_you_can_v2.html"
    else:
        template_path = ROOT / "src" / "catch_me_template.html"
        out_path = ROOT / "output" / "adversarial" / "game" / "catch_me_if_you_can.html"
    payload = build_game_payload()
    written = render_html(payload, template_path, out_path)
    print(f"Wrote standalone game to {written} ({written.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
