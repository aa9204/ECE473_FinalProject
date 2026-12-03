"""Deterministic synthetic tests for Catch Me If You Can game builder."""
from __future__ import annotations

import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from adversarial_detector_tradeoff import (  # noqa: E402
    _simulate_entered_rotation,
    _simulate_resolved_rotation,
)
from build_catch_me_game import (  # noqa: E402
    _assign_entered_rotation,
    _assign_resolved_rotation,
    _assign_score_triggered_rotation,
    compute_pit_thresholds_for_timestamps,
    render_html,
)


def _synthetic_positions() -> pd.DataFrame:
    rows = []
    # 12 wallets, 5 markets each, resolving at t = 100, 200, 300, 400, 500
    for w_idx in range(12):
        for m_idx in range(5):
            avail = float((m_idx + 1) * 100)
            roi = 0.05 * (w_idx + 1) + 0.01 * m_idx
            rows.append({
                "wallet": f"0xwallet_{w_idx:02d}",
                "condition_id": f"cid_{m_idx}",
                "entry_ts": avail - 50.0,
                "outcome_available_ts": avail,
                "gross_roi": roi,
                "gross_capital": 100.0,
                "gross_pnl": 100.0 * roi,
            })
    return pd.DataFrame(rows)


def test_pit_thresholds_exclude_future_outcomes() -> None:
    pos = _synthetic_positions()
    # Query at t=200: strictly outcome_available_ts < 200 -> only t=100 (n=1 per wallet)
    # So for min_k=2, n_elig must be 0!
    _, bundle = compute_pit_thresholds_for_timestamps(
        pos, pos, np.array([200.0, 200.1, 300.1]), min_ks=(2, 3)
    )
    st_k2 = bundle["states_by_k"]["2"]
    # At t=200.0 -> latest state_ts < 200 is 100.0 -> n_markets=1 < 2 -> n_elig == 0
    s_at_200 = [s for s in st_k2 if s["state_ts"] == 100.0][0]
    assert s_at_200["n_elig"] == 0
    assert s_at_200["roi_t"]["p90"] is None

    # At t=200.1 -> latest state_ts < 200.1 is 200.0 -> n_markets=2 >= 2 -> n_elig == 12
    s_after_200 = [s for s in st_k2 if s["state_ts"] == 200.0][0]
    assert s_after_200["n_elig"] == 12
    assert s_after_200["roi_t"]["p90"] is not None
    assert s_after_200["eb_skill"]["p90"] is not None
    assert s_after_200["raw_mean_roi"]["p90"] is not None


def test_rotation_assignments_match_repo_simulators() -> None:
    mkts = pd.DataFrame({
        "condition_id": [f"c{i}" for i in range(7)],
        "entry_ts": [10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0],
        "outcome_available_ts": [15.0, 25.0, 35.0, 45.0, 55.0, 65.0, 75.0],
        "gross_roi": [0.10, 0.12, 0.11, 0.13, 0.14, 0.15, 0.16],
    })
    k = 3
    budget = 10
    ent_assign = _assign_entered_rotation(mkts, k=k, budget=budget)
    res_assign = _assign_resolved_rotation(mkts, k=k, budget=budget)
    assert len(set(ent_assign)) == _simulate_entered_rotation(mkts, k=k)
    assert len(set(res_assign)) == _simulate_resolved_rotation(mkts, k=k)

    # Budget cap respected
    capped = _assign_entered_rotation(mkts, k=k, budget=2)
    assert set(capped).issubset({1, 2})

    # Score-triggered rotation stays within budget
    pos = _synthetic_positions()
    _, bundle = compute_pit_thresholds_for_timestamps(pos, pos, np.array([250.0, 550.0]), min_ks=(3,))
    scr_assign = _assign_score_triggered_rotation(
        mkts, k=3, budget=3, states_list=bundle["states_by_k"]["3"]
    )
    assert len(scr_assign) == len(mkts)
    assert set(scr_assign).issubset({1, 2, 3})


def test_render_html_injects_payload_cleanly(tmp_path: Path) -> None:
    template = tmp_path / "tpl.html"
    template.write_text("<html><script>/*__GAME_DATA_JSON__*/</script></html>", encoding="utf-8")
    out = tmp_path / "out.html"
    payload = {"meta": {"title": "Test"}, "subjects": []}
    render_html(payload, template, out)
    txt = out.read_text(encoding="utf-8")
    assert "/*__GAME_DATA_JSON__*/" not in txt
    assert json.dumps(payload, separators=(",", ":")) in txt


def test_v2_template_constraints_and_privacy() -> None:
    from build_catch_me_game import SELECTED_SUBJECTS

    tpl = (ROOT / "src" / "catch_me_template_v2.html").read_text(encoding="utf-8")
    assert "http://" not in tpl and "https://" not in tpl
    for marker in [
        "CATCH ME IF YOU CAN",
        "Quick Demo",
        "Two-Player Challenge",
        "How to Play",
        "Presentation Mode",
        "Historically High-Ranked",
        "Matched Ordinary",
        "GHOST DETECTED",
        "NEVER CLASSIFIED",
        "ROUND IN PROGRESS",
        "Lock Ghost &amp; Pass to Hunter",
    ]:
        assert marker in tpl, f"Missing UI element: {marker}"

    v2_out = ROOT / "output" / "adversarial" / "game" / "catch_me_if_you_can_v2.html"
    if v2_out.exists():
        html = v2_out.read_text(encoding="utf-8")
        for s in SELECTED_SUBJECTS:
            assert s["wallet"] not in html, f"Leaked wallet {s['wallet']} in v2 HTML"


def test_v1_v2_simulation_exact_parity_via_node() -> None:
    import re
    import shutil
    import subprocess

    node_bin = shutil.which("node")
    v1_path = ROOT / "output" / "adversarial" / "game" / "catch_me_if_you_can.html"
    v2_path = ROOT / "output" / "adversarial" / "game" / "catch_me_if_you_can_v2.html"
    if not node_bin or not v1_path.exists() or not v2_path.exists():
        return

    def _extract_bundle(path: Path) -> tuple[str, str]:
        txt = path.read_text(encoding="utf-8")
        m_data = re.search(r'<script id="game-data" type="application/json">(.*?)</script>', txt, re.S)
        m_js = re.search(r'<script>\s*const GAME_DATA = .*?function simulateTimeline\(\) \{.*?\n\}\n', txt, re.S)
        assert m_data and m_js, f"Could not extract script from {path}"
        return m_data.group(1), m_js.group(0).replace("<script>", "")

    d1, js1 = _extract_bundle(v1_path)
    d2, js2 = _extract_bundle(v2_path)
    assert json.loads(d1) == json.loads(d2), "Embedded JSON payloads differ between v1 and v2!"

    # Run identical grid of configurations in Node for both v1 and v2 engines
    driver = r"""
    const vm = require("vm");
    const fs = require("fs");
    function runEngine(dataJson, engineSrc) {
      let curQuantile = "p90";
      let curMinK = 3;
      let curEst = "roi_t";
      let curStrat = "resolved";
      let curCost = 50;
      const DATA_OBJ = JSON.parse(dataJson);
      const ctx = {
        document: {
          getElementById(id) {
            if (id === "quantileSelect") return { value: curQuantile };
            if (id === "minKSelect") return { value: String(curMinK) };
            if (id === "estimatorSelect") return { value: curEst };
            if (id === "ghostStrategySelect") return { value: curStrat };
            if (id === "budgetInput") return { value: String(ctx.state.budget) };
            if (id === "idCostInput") return { value: String(curCost) };
            return { textContent: dataJson };
          }
        },
        recomputeAndRender() {},
        stopPlay() {},
        Math, Number, String, Array, Object, Set, JSON, isFinite, parseInt, parseFloat,
      };
      const cleanSrc = engineSrc
        .replace(/const GAME_DATA = .*?;/, "var GAME_DATA = " + dataJson + ";")
        .replace(/\blet state =/, "var state =");
      vm.runInNewContext(cleanSrc, ctx);

      const results = [];
      for (let sIdx = 0; sIdx < DATA_OBJ.subjects.length; sIdx++) {
        for (const strat of ["single", "entered", "resolved", "score"]) {
          for (const est of ["roi_t", "eb_skill", "raw_mean_roi"]) {
            for (const mk of [2, 3, 5, 10]) {
              for (const q of ["p80", "p90", "p95"]) {
                for (const budget of [1, 3, 6]) {
                  ctx.state.subjectIdx = sIdx;
                  ctx.state.budget = budget;
                  curStrat = strat;
                  curEst = est;
                  curMinK = mk;
                  curQuantile = q;
                  ctx.applyGhostStrategy();
                  const sim = ctx.simulateTimeline();
                  const scores = sim.events.map(e => e.pit ? [e.pit.score, e.pit.thresh, e.pit.status, e.pit.n] : null);
                  results.push({
                    sIdx, strat, est, mk, q, budget,
                    assignments: ctx.state.assignments.slice(),
                    firstDetectTs: sim.firstDetectTs,
                    capExposed: sim.capExposed,
                    fracCapExposed: sim.fracCapExposed,
                    usedIdsCount: sim.usedIdsCount,
                    totalIdCost: sim.totalIdCost,
                    nEligEvents: sim.nEligEvents,
                    nClassEvents: sim.nClassEvents,
                    scores,
                  });
                }
              }
            }
          }
        }
      }
      return results;
    }
    const [d1, j1, d2, j2] = JSON.parse(fs.readFileSync(0, "utf8"));
    const r1 = runEngine(d1, j1);
    const r2 = runEngine(d2, j2);
    if (r1.length !== r2.length) throw new Error("Length mismatch");
    for (let i = 0; i < r1.length; i++) {
      if (JSON.stringify(r1[i]) !== JSON.stringify(r2[i])) {
        throw new Error("Mismatch at config " + i + ": " + JSON.stringify(r1[i]) + " vs " + JSON.stringify(r2[i]));
      }
    }
    console.log("PARITY_OK:" + r1.length);
    """
    proc = subprocess.run(
        [node_bin, "-e", driver],
        input=json.dumps([d1, js1, d2, js2]),
        text=True,
        capture_output=True,
    )
    assert proc.returncode == 0, f"Node failed:\n{proc.stderr}\n{proc.stdout}"
    assert "PARITY_OK:2592" in proc.stdout, proc.stdout
