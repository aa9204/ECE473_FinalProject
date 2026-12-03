# Stage 2 Methodology: Differentiating Anticipatory vs. Reactive Trading Skill

**Status:** Exploratory Stage 2 extension (not part of `PREREGISTRATION.md`).
**Authoritative data:** `data/processed/corrected/phase1b.v1/{us,nonus,ge}/` (`executions.csv.gz`, `positions.csv.gz`) and `data/interim/markets*.csv`.

---

## 1. Observable Market Price Series (`src/stage2_prices.py`)

Because historical public price-history and order-book snapshots are unavailable in the repository, all Stage 2 price series are **transaction-price proxies** constructed from corrected `phase1b.v1` executions, never midpoint quotes or executable offers:

1. **Normalization and deduplication:** All prices are expressed in outcome-0 probability terms (`p0`). Underlying transactions are deduplicated per `(condition_id, tx_hash)` (preferring the taker representation, or USDC-weighted `p0` otherwise) and sorted by `(condition_id, timestamp, tx_hash)`.
2. **Own-execution exclusion:** For any evaluated execution by wallet `i` in market `m`, all `tx_hash` values in which wallet `i` participated (either as maker or taker) are excluded when matching `p(m, t-)`, `p(m, t-L)`, `p(m, t+h)`, trailing activity, and volatility.
3. **Strict chronological matching without outcome substitution:**
   - **Pre-trade reference `p(m, t-)`:** Latest eligible transaction strictly before `t` (`ref_t < t`), within primary tolerance `15 min` (alternative `30 min`).
   - **Forward reference `p(m, t+h)`:** Latest eligible transaction in `(t, t + h]` with `t + h < resolution_ts`, within Phase 1D tolerances (`h = 1h`: `15 min` primary / `30 min` alt; `h = 24h`: `2h` primary / `4h` alt). Terminal outcomes (`outcome0`) are **never** substituted for missing intramarket prices, and future observations beyond `t + h` are never interpolated.

## 2. Anticipatory Skill (`A`)

Eligible trades are exposure-increasing executions (`build_quantity > 0`, i.e., `position_action` in `{"opening", "increasing", "reversing"}`) occurring strictly before `resolution_ts`. For wallet `i`, market `m`, execution time `t`, and horizon `h in {1h, 24h}`:

- **Directional anticipation:** `A(i, m, t, h) = d(i, m, t) * [p(m, t+h) - p(m, t-)]`
- **Execution-price markout (reported separately):** `M_exec(i, m, t, h) = d(i, m, t) * [p(m, t+h) - p0]`

To separate anticipation from trend-following, we also compute `prior_move(m, t, L) = p(m, t-) - p(m, t-L)` (`L in {1h, 6h, 24h}`), `p0`, market age (`life`), `log(1 + hours_to_res)`, `log(1 + recent_usdc_24h)`, and trailing 24h transaction-price volatility (`volatility_24h`), and estimate a market-fixed-effects regression of `A_24h` on `dir0 * prior_move_1h` and controls with `event_slug`-clustered standard errors.

## 3. Reactive Skill (`R`)

1. **Market-level price-movement events:** On the deduplicated market series (independent of any single wallet), we compute `M(m, t, L) = p(m, t-) - p(m, t-L)` at `L = 1h` primary (`L = 6h` sensitivity), strictly before `resolution_ts`.
2. **Training-only threshold calibration:** `theta_L` is calibrated strictly on training-split markets as the 90th percentile of `|M(m, t, L)|` (with fixed `|M| >= 0.05` as sensitivity). Non-overlapping events are selected chronologically with a per-market cooldown of `L`.
3. **Response classification:** Exposure-increasing executions in `(t_event, t_event + W]` (`W = 1h` primary, `W = 6h` sensitivity), excluding any wallet that participated in `event_tx_hash`, are classified as **momentum** (`dir0 * sign(M) > 0`) or **contrarian** (`dir0 * sign(M) < 0`). Reactive performance is `R(i, m, t, h) = d(i, m, t) * [p(m, t+h) - p(m, t-)]`.

## 4. Wallet-Level Aggregation, Chronology, and Inference (`src/stage2_skill.py`)

- **Market-then-wallet aggregation:** Execution scores are averaged within `(wallet, condition_id)` first so fragmented trades in one market do not receive extra weight. Wallet-level summaries report `mean_score` and standardized `S(i) = mean(i) / [sd(i) / sqrt(n(i))]` over `n(i) >= 5` training markets (`min_n = 3` sensitivity), with zero-variance and insufficient-market exclusions recorded explicitly.
- **Chronological separation:** Markets are split by `resolution_ts` matching Phase 1E (50% US, 40% Non-US, 50% GE). Evaluation executions for wallet `i` must occur strictly after `i`'s latest training markout target timestamp (and latest `outcome_available_ts = closed_ts.fillna(resolution_ts)` when comparing against ROI).
- **Inference:** Exploratory hypotheses H2a (`S_A -> Future A`), H2b (`S_R -> Future R`), H2c (`S_A` vs. `S_R` and the 3×2 out-of-sample matrix with Stage 1 `ROI_t` and `gross_EB`) are evaluated using Spearman rank correlations, 1,000 finite-corrected wallet-label permutations `(b + 1) / (B + 1)`, and 500 `event_slug`-block bootstrap draws (including paired bootstrap contrasts on identical eligible wallet samples).
- **2×2 Wallet Profiles:** Jointly eligible wallets are split at training medians of `S_A` and `S_R` into `High-A / High-R`, `High-A / Low-R`, `Low-A / High-R`, and `Low-A / Low-R` using training-period scores only.
