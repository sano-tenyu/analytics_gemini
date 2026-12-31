# -*- coding: utf-8 -*-
"""Read-only aggregator to re-evaluate Codex & Gemini hypotheses (pre-correction p vs post-correction q)."""
from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

CODEX_OUT = Path("/Users/tenyu/未来想像プロジェクト/analytics_test2/output")
GEMINI_OUT = Path("/Users/tenyu/未来想像プロジェクト/analytics_gemini/output")


def _f(val: object) -> float | None:
    if val in (None, "", "None", "—", "NA", "nan"):
        return None
    try:
        return float(val)
    except Exception:
        return None


def _classify(p: float | None, q: float | None, undet: bool = False) -> str:
    if undet or (p is None and q is None):
        return "4_判定不能"
    if p is not None and q is not None:
        if p < 0.05 and q < 0.05:
            return "1_補正前・補正後ともに有意"
        if p < 0.05 and q >= 0.05:
            return "2_補正前のみ有意"
        return "3_補正前・補正後ともに非有意"
    if p is not None:
        return "2_補正前のみ有意" if p < 0.05 else "3_補正前・補正後ともに非有意"
    # q only (e.g., Phase F legacy archive where raw p was not saved)
    return "1_補正前・補正後ともに有意(qのみ記録)" if q < 0.05 else "3_補正前・補正後ともに非有意(qのみ記録)"


def _sig_label(val: float | None) -> str:
    if val is None:
        return "未記録/判定不能"
    return "有意 (p<0.05)" if val < 0.05 else "非有意 (>=0.05)"


def _q_sig_label(val: float | None) -> str:
    if val is None:
        return "未補正/未記録"
    return "有意 (q<0.05)" if val < 0.05 else "非有意 (>=0.05)"


def main() -> None:
    # Load Codex sources
    with (CODEX_OUT / "phase_k_n4_correction_run01/analysis_result_master.csv").open() as fp:
        arm = list(csv.DictReader(fp))
    with (CODEX_OUT / "phase_k_n4_correction_run01/hypothesis_master.csv").open() as fp:
        hm = list(csv.DictReader(fp))
    with (CODEX_OUT / "phase_k_r3_2_comprehensive_review_20261218/hypothesis_36_review.csv").open() as fp:
        f36 = {f"F{int(r['hypothesis_id']):02d}": r for r in csv.DictReader(fp)}
    with (CODEX_OUT / "phase_k_r3_3_pitcher_hypothesis_analysis_20261223_r3/hypothesis_multiple_testing.csv").open() as fp:
        k33_mt = {r["id"]: r for r in csv.DictReader(fp)}
    with (CODEX_OUT / "phase_k_r3_4_vector_momentum_analysis_20261225/adjusted_association.csv").open() as fp:
        kr34 = list(csv.DictReader(fp))

    # Load Gemini sources
    q22_q26 = json.loads((GEMINI_OUT / "g_q22_q26_audit_v1.json").read_text())
    gh12_cm = json.loads((GEMINI_OUT / "g_gh12_count_matched_v1.json").read_text())
    g_stat = json.loads((GEMINI_OUT / "g_stat_metrics_2026train_v1.json").read_text())

    # Index analysis_result_master by spec+version+inference
    arm_by_spec: dict[tuple[str, str, str], dict] = {}
    for r in arm:
        arm_by_spec[(r["version"], r["spec"], r["inference"])] = r

    # 1. Build G_Pre_Correction_Only_Significant_Details_20261231.csv
    pre_only_rows: list[dict] = []
    for r in arm:
        if r["version"] not in ("KN3", "KN4", "KN4C"):
            continue
        p = _f(r["p"])
        q = _f(r["q"])
        if p is not None and q is not None and p < 0.05 and q >= 0.05:
            eff = r["effect"] or r["effect_pp"] or r["delta"]
            ci_l = r["ci_low"] or r["ci_low_pp"]
            ci_h = r["ci_high"] or r["ci_high_pp"]
            fam = r["family"]
            corr = r["correction"]
            fsize = r["family_size"]
            reason = (
                f"{corr}(family_size={fsize})によりp={p:.5f}がq={q:.4f}へ拡大"
                if corr == "Holm"
                else f"BH(family_size={fsize})の{fam}族内で順位補正されq={q:.4f}>=0.05"
            )
            pre_only_rows.append({
                "source_track": f"Codex {r['version']}",
                "spec_or_id": r["spec"],
                "inference": r["inference"] or r["interval_method"] or "default",
                "endpoint": r["endpoint"],
                "n": r["n"],
                "games": r["games"],
                "effect": eff,
                "ci_95": f"[{ci_l}, {ci_h}]",
                "raw_p": f"{p:.6g}",
                "adjusted_q": f"{q:.6g}",
                "correction": corr,
                "family": fam,
                "family_size": fsize,
                "mde80": r["mde80"],
                "why_q_nonsig": reason,
            })

    # Add K-R3.4 pre-only significant rows
    for r in kr34:
        p = _f(r["p_value"])
        q = _f(r["q_value"])
        if p is not None and q is not None and p < 0.05 and q >= 0.05:
            pre_only_rows.append({
                "source_track": "Codex K-R3.4",
                "spec_or_id": f"{r['domain']}-h{r['h']}-{r['feature']}",
                "inference": f"cluster({r['clusters']})",
                "endpoint": r["domain"],
                "n": r["n"],
                "games": r["clusters"],
                "effect": r["effect"],
                "ci_95": f"[{r['ci_low']}, {r['ci_high']}]",
                "raw_p": f"{p:.6g}",
                "adjusted_q": f"{q:.6g}",
                "correction": "BH",
                "family": "vector_90specs",
                "family_size": "90",
                "mde80": r["MDE80"],
                "why_q_nonsig": f"3目的×6horizon×5特徴量=90検定族(BH)でq={q:.4f}へ拡大（効果<MDE80）",
            })

    pre_only_path = GEMINI_OUT / "G_Pre_Correction_Only_Significant_Details_20261231.csv"
    with pre_only_path.open("w", newline="") as fp:
        w = csv.DictWriter(fp, fieldnames=list(pre_only_rows[0].keys()))
        w.writeheader()
        w.writerows(pre_only_rows)

    # 2. Build G_Hypothesis_Individual_Reevaluation_20261231.csv (142 Codex + 14 Gemini = 156 rows)
    indiv_rows: list[dict] = []

    # Helper to find best linked result in analysis_result_master for a hypothesis_master row
    def lookup_codex(row: dict) -> tuple[str, str, str, str, str, str, str, str, str, str, str, str, str]:
        hid = row["hypothesis_id"]
        origin = row["origin"]
        # F01..F36
        if hid in f36:
            fr = f36[hid]
            n_str = f"A={fr['n_A']}, B={fr['n_B']}"
            q = _f(fr["q_value"])
            undet = fr["classification"] in ("insufficient_overlap", "insufficient_data")
            cat = _classify(None, q, undet=undet)
            return (
                "2026_train (legacy F)",
                n_str,
                "未記録",
                fr["effect"],
                f"[{fr['ci_low']}, {fr['ci_high']}]",
                "未記録(qのみ保存)",
                fr["q_value"],
                "BH(36仮説族)",
                "Phase_F_36",
                "未記録(qから逆算禁止)",
                _q_sig_label(q),
                cat,
                f"旧F36再集計({fr['classification']})。raw p値未保存のためp逆算は行わない。",
            )
        # P01..P12 (K-R3-3)
        if hid in k33_mt:
            pr = k33_mt[hid]
            p = _f(pr["p_value"])
            q = _f(pr["q_value"])
            undet = pr["classification"] == "検証不能"
            cat = _classify(p, q, undet=undet)
            return (
                "2026_train (K-R3.3)",
                row["n"] or "台帳参照",
                "未記録",
                row["effect"],
                f"[{row['ci_low']}, {row['ci_high']}]",
                pr["p_value"] or "未算出",
                pr["q_value"],
                "BH(primary_13 / P06_secondary)",
                pr["family"],
                _sig_label(p),
                _q_sig_label(q),
                cat,
                f"K-R3.3投手仮説({pr['classification']})。",
            )
        # K-N4 / K-N4-Correction linked specs
        spec = row["kn4_spec"]
        if spec:
            # Find matching row in arm (prefer KN4C additive, then KN4, then KN3)
            match = None
            for ver, inf in [("KN4C", "additive"), ("KN4C", ""), ("KN4", ""), ("KN3", "")]:
                if (ver, spec, inf) in arm_by_spec:
                    match = arm_by_spec[(ver, spec, inf)]
                    break
            if match is None:
                for r in arm:
                    if r["spec"] == spec and r["version"] in ("KN4C", "KN4", "KN3"):
                        match = r
                        break
            if match is not None:
                p = _f(match["p"])
                q = _f(match["q"])
                eff = match["effect"] or match["effect_pp"] or match["delta"] or row["kn4_effect"]
                ci_l = match["ci_low"] or match["ci_low_pp"] or row["kn4_ci_low"]
                ci_h = match["ci_high"] or match["ci_high_pp"] or row["kn4_ci_high"]
                ess = f"E={match['ess_E']}, C={match['ess_C']}" if match["ess_E"] else (match["ess_unweighted"] or "未記録")
                cat = _classify(p, q, undet=(match["status"] in ("insufficient_support", "not_estimable")))
                return (
                    f"2026_train ({match['version']})",
                    f"n={match['n'] or row['kn4_n']}, games={match['games']}",
                    ess,
                    eff,
                    f"[{ci_l}, {ci_h}]",
                    match["p"] or "未記録",
                    match["q"] or row["kn4_q"] or "未記録",
                    f"{match['correction']}({match['family_size']})" if match["correction"] else "未記録",
                    match["family"] or origin,
                    _sig_label(p),
                    _q_sig_label(q),
                    cat,
                    f"仕様={spec}; 推論={match['inference'] or match['interval_method'] or 'default'}; 状態={match['status']}",
                )
        # Fallback for K-N0 / K-R1 / K-R2 / K-R3-4 / K-R3-5 without direct KN4C spec
        q = _f(row["kn4_q"] or row["q"])
        cat = "4_判定不能" if q is None and row["decision"] in ("inconclusive", "insufficient_data", "pending", "") else _classify(None, q)
        return (
            f"2026_train ({origin})",
            f"n={row['kn4_n'] or row['n']}",
            "未記録",
            row["kn4_effect"] or row["effect"],
            f"[{row['kn4_ci_low'] or row['ci_low']}, {row['kn4_ci_high'] or row['ci_high']}]",
            "未記録(台帳qのみ)",
            row["kn4_q"] or row["q"] or "未記録",
            "原工程台帳",
            origin,
            "未記録(p未保存)",
            _q_sig_label(q),
            cat,
            f"台帳判定={row['decision']} / KN4処置={row['kn4_disposition']}; 重複変異は関連整理。",
        )

    for r in hm:
        (data_used, n_games, ess, eff, ci95, raw_p, adj_q, corr_m, fam, pre_sig, post_sig, cat, issues) = lookup_codex(r)
        indiv_rows.append({
            "hypothesis_id": r["hypothesis_id"],
            "track": "Codex",
            "hypothesis_content": r["hypothesis"],
            "data_used": data_used,
            "exposure_and_endpoint": f"{r['event']} -> {r['endpoint']} ({r['clock']})",
            "comparison_and_adjustments": f"actor={r['actor']}, method={r['method']}, scope={r['scope']}",
            "n_and_games": n_games,
            "effective_sample_size": ess,
            "effect_size": eff,
            "ci_95": ci95,
            "raw_p_value": raw_p,
            "adjusted_q_value": adj_q,
            "correction_method": corr_m,
            "testing_family": fam,
            "pre_correction_significance": pre_sig,
            "post_correction_significance": post_sig,
            "evaluation_category": cat,
            "constraints_and_issues": issues,
        })

    # Add Gemini 14 hypotheses (G-H01 .. G-H14)
    cr1 = q22_q26["q22_cr1_on_2026train"]
    bh7 = {x["test"]: x for x in q22_q26["q23_bh_fdr_recomputed"]}
    gh05 = g_stat["gh05_pitcher_change"]["effects_shock_minus_calm"]
    dml = g_stat["dml_and_lp"]["targets"]
    gh12_32 = gh12_cm["next_pa_full_count_3_2_only"]
    gh12_np = gh12_cm["next_pitch_count_stratified"]

    gemini_specs = [
        ("G-H01", "勝敗・得点期待値の過剰持続性 (RE24/reach)", "2026_train (eval 1,032G)", "Z-p履歴 -> y_re24 / y_reach", "前方拡大窓DML + CR1クラスタ分散", f"n={cr1['G-H01_y_re24']['n_obs']}, games={cr1['G-H01_y_re24']['n_games']}", "ゲーム単位CR1", f"{cr1['G-H01_y_re24']['theta']:.5f} (RE24)", f"[{cr1['G-H01_y_re24']['ci95_cr1'][0]:.5f}, {cr1['G-H01_y_re24']['ci95_cr1'][1]:.5f}]", f"{cr1['G-H01_y_re24']['p_cr1']:.6f}", f"{bh7['G-H01_y_re24_cr1']['q_bh_recomputed']:.6f}", "BH(7検定族)", "Gemini_BH_7", "非有意 (>=0.05)", "非有意 (>=0.05)", "3_補正前・補正後ともに非有意", "y_reachもp=0.4757, q=0.6659で非有意。当日調子(A2)交絡あり。"),
        ("G-H02", "予想外度(Z-p)と結果ベース表現の差", "2026_train (eval 1,377G)", "Z-p | RE24残差 -> y_re24", "DML + 試合内置換", f"n={g_stat['dml_and_lp']['n_obs_dml']}, games=1377", "置換検定", f"{g_stat['dml_and_lp']['gh02_zmp_given_re24']['theta']:.5f}", "置換検定", f"{g_stat['dml_and_lp']['gh02_zmp_given_re24']['perm_p']:.6f}", "未補正(探索)", "未補正(探索)", "Gemini_DML_exploratory", "非有意 (>=0.05)", "未補正/非有意", "3_補正前・補正後ともに非有意", "Z-pはRE24条件付け下で追加説明力なし。"),
        ("G-H03", "事前期待確率(p_pre)モデルの較正", "2026_train (ref 328G)", "文脈特徴量 -> y_reach", "前方時系列分割較正", "ref 328G / eval 1,377G", "-", "-", "-", "-", "-", "-", "基盤工程(検定外)", "未検定", "未検定", "4_判定不能", "基礎モデル較正工程であり独立確認仮説ではない。"),
        ("G-H04", "情報不足・測定品質不足による判定不能領域", "2026_train", "打球質/球審ID等", "欠測・測定監査", "-", "-", "-", "-", "-", "-", "-", "測定監査(検定外)", "未検定", "未検定", "4_判定不能", "打球速度・角度・球審ID未取得のため測定不能。"),
        ("G-H05", "投手交代(中継ぎ登板)を跨ぐ波及", "2026_train (2,400交代)", "交代前ショック vs 平穏 -> y_reach / a_fps", "交代時共変量調整(境界)", f"n={gh05['y_reach']['n']}", "境界層別", f"{gh05['y_reach']['adj_diff']:.5f} (reach)", f"[{gh05['y_reach']['ci_low']:.5f}, {gh05['y_reach']['ci_high']:.5f}]", f"{bh7['G-H05_y_reach_orig_ci']['p_exact_computed']:.6f}", f"{bh7['G-H05_y_reach_orig_ci']['q_bh_recomputed']:.6f}", "BH(7検定族)", "Gemini_BH_7", "非有意 (>=0.05)", "非有意 (>=0.05)", "3_補正前・補正後ともに非有意", "a_fpsもdiff=+0.0079 [-0.0287, +0.0479]で非有意。"),
        ("G-H06", "攻守交代を跨ぐ半回波及(ピンチ脱出->次攻撃初球Swing)", "2026_train (eval 1,032G)", "ピンチ脱出 vs 平穏 -> a_fps_strict", "半回境界 + CR1クラスタ分散", f"n={cr1['G-H06_a_fps_strict']['n_obs']}, games={cr1['G-H06_a_fps_strict']['n_games']}", "ゲーム単位CR1", f"{cr1['G-H06_a_fps_strict']['diff']*100:.3f} pp", f"[{cr1['G-H06_a_fps_strict']['ci95_cr1'][0]*100:.3f}, {cr1['G-H06_a_fps_strict']['ci95_cr1'][1]*100:.3f}] pp", f"{cr1['G-H06_a_fps_strict']['p_cr1']:.6f}", f"{bh7['G-H06_a_fps_strict_cr1']['q_bh_recomputed']:.6f}", "BH(7検定族)", "Gemini_BH_7", "有意 (p<0.05)", "有意 (q<0.05)", "1_補正前・補正後ともに有意", "厳格初球Swingのみ有意。y_reachはp=0.3602, q=0.6304で非有意。Codex対照群と定義が異なる。"),
        ("G-H07", "行動変化を介した間接媒介効果", "2026_train", "H -> A -> Y", "因果媒介監査", "-", "-", "-", "-", "-", "-", "-", "識別不能(監査)", "未検定", "未検定", "4_判定不能", "中間交絡(collider bias)により非識別。"),
        ("G-H08", "行動変化(初球Swing)と結果変化(RE24/reach)の分離", "2026_train (eval 1,032G)", "過去RE24履歴 -> a_fps_strict", "前方拡大窓DML + CR1クラスタ分散", f"n={cr1['G-H08_a_fps_strict']['n_obs']}, games={cr1['G-H08_a_fps_strict']['n_games']}", "ゲーム単位CR1", f"+{cr1['G-H08_a_fps_strict']['theta']*100:.3f} pp (1SD=+1.182pp)", f"[{cr1['G-H08_a_fps_strict']['ci95_cr1'][0]*100:.3f}, {cr1['G-H08_a_fps_strict']['ci95_cr1'][1]*100:.3f}] pp", f"{cr1['G-H08_a_fps_strict']['p_cr1']:.6f}", f"{bh7['G-H08_a_fps_strict_cr1']['q_bh_recomputed']:.6f}", "BH(7検定族)", "Gemini_BH_7", "有意 (p<0.05)", "有意 (q<0.05)", "1_補正前・補正後ともに有意", "初球Swingのみ関連あり。当日調子(A2)との完全識別はDML単独では不可。"),
        ("G-H09", "過剰反応 vs 合理的適応の識別", "2026_train", "行動変化 vs 最適応答", "理論・識別監査", "-", "-", "-", "-", "-", "-", "-", "未実装(確認待ち)", "未検定", "未検定", "4_判定不能", "期待得点変化なしでのSwing変化だが合理的戦略変更との区別は未確立。"),
        ("G-H10", "多ホライゾン持続性(h=1..5 Local Projections)", "2026_train (1,377G)", "過去履歴 -> h=1..5 y_re24", "Local Projections + 置換", f"n={g_stat['dml_and_lp']['gh10_local_projections']['h1']['n']}..{g_stat['dml_and_lp']['gh10_local_projections']['h5']['n']}", "置換検定", "h1:+0.0024..h5:-0.0039", "すべて0跨ぎ", f"{dml['y_re24']['perm_p']:.4f}", "未補正(非有意)", "未補正(探索)", "Gemini_LP", "非有意 (>=0.05)", "非有意 (>=0.05)", "3_補正前・補正後ともに非有意", "全ホライゾンで結果への持続的影響は未確認。"),
        ("G-H11", "増幅・減衰・消失・反転の規則性", "2026_train", "基礎持続を前提とした動学", "構造監査", "-", "-", "-", "-", "-", "-", "-", "識別不能(監査)", "未検定", "未検定", "4_判定不能", "基礎持続効果(G-H01/H10)が未確認のため反転の識別不能。"),
        ("G-H12", "投球判定境界(1inch)プラセボ・次球 vs 次打席(3-2)", "2026_train (1,377G)", "called_strike vs ball -> 次球/次打席", "カウント完全層別", f"次球n={gh12_np['next_pitch_swing']['n']}, 3-2次打席n={gh12_32['y_reach']['n_strike']}+{gh12_32['y_reach']['n_ball']}", "層別Bootstrap / CR1", f"次球swing:+{gh12_np['next_pitch_swing']['adj_diff']*100:.2f}pp / 3-2次打席y_reach:{gh12_32['y_reach']['diff']*100:.2f}pp", f"次球:[+4.08,+7.49]pp / 3-2:[-9.15,+8.28]pp", f"3-2 y_reach p={q22_q26['q23_bh_fdr_recomputed'][6]['p_exact_computed']:.4f}", f"3-2 y_reach q={q22_q26['q23_bh_fdr_recomputed'][6]['q_bh_recomputed']:.4f}", "BH(7検定族:3-2)", "Gemini_BH_7 / 次球層別", "次球行動はCI非0 / 3-2次打席は非有意", "3-2次打席は非有意", "3_補正前・補正後ともに非有意", "次球行動変化はカウント層別後も残存(ただし位置連続差の残余あり)。3-2次打席はMDE=12.42ppで検出力不足（効果不存在は未確認）。"),
        ("G-H13", "DL潜在空間による同状態・異履歴分離(M05 vs M06)", "2026_train (1,377G)", "投球系列 -> y_reach / 潜在空間", "前方分割 + 5シードM05 vs 非Pad M06", "5シード前方分割", "-", "loss_diff=-0.00046", "-", "-", "-", "-", "DL実験(D-07)", "非有意(実用差なし)", "未確立", "3_補正前・補正後ともに非有意", "M05 vs M06差は極微小でM06帰無群とのR差も未確立。"),
        ("G-H14", "DL表現の軌道・方向安定性(CKA)", "2026_train (5シード)", "潜在軌跡の幾何安定性", "5シードCKA比較", "5シード", "-", "CKA=0.9031", "-", "-", "-", "-", "DL幾何監査", "表現安定のみ", "流れ未確立", "4_判定不能", "表現安定性(CKA=0.9031)と流れの実証は別問題。"),
    ]
    for g in gemini_specs:
        indiv_rows.append({
            "hypothesis_id": g[0],
            "track": "Gemini",
            "hypothesis_content": g[1],
            "data_used": g[2],
            "exposure_and_endpoint": g[3],
            "comparison_and_adjustments": g[4],
            "n_and_games": g[5],
            "effective_sample_size": g[6],
            "effect_size": g[7],
            "ci_95": g[8],
            "raw_p_value": g[9],
            "adjusted_q_value": g[10],
            "correction_method": g[11],
            "testing_family": g[12],
            "pre_correction_significance": g[13],
            "post_correction_significance": g[14],
            "evaluation_category": g[15],
            "constraints_and_issues": g[16],
        })

    indiv_path = GEMINI_OUT / "G_Hypothesis_Individual_Reevaluation_20261231.csv"
    with indiv_path.open("w", newline="") as fp:
        w = csv.DictWriter(fp, fieldnames=list(indiv_rows[0].keys()))
        w.writeheader()
        w.writerows(indiv_rows)

    # 3. Build G_Pre_vs_Post_Correction_Comparison_20261231.csv (by track/phase)
    summary_groups = []
    # Codex Phase F (36)
    f_cats = Counter(r["evaluation_category"] for r in indiv_rows if r["track"] == "Codex" and r["hypothesis_id"].startswith("F"))
    summary_groups.append(("Codex Phase F (36仮説)", "qのみ記録(p未保存)", sum(f_cats.values()), f_cats["1_補正前・補正後ともに有意(qのみ記録)"], f_cats["2_補正前のみ有意"], f_cats["3_補正前・補正後ともに非有意(qのみ記録)"], f_cats["4_判定不能"], "BH(36)", "raw p値未保存のためqからpを逆算しない。F10,F20,F21,F26,F27のみq<0.05。"))
    # Codex K-R3.3 (15 pitcher specs)
    p_cats = Counter(r["evaluation_category"] for r in indiv_rows if r["track"] == "Codex" and r["hypothesis_id"] in k33_mt)
    summary_groups.append(("Codex K-R3.3 (投手15仕様)", "p・q両方記録", sum(p_cats.values()), p_cats["1_補正前・補正後ともに有意"], p_cats["2_補正前のみ有意"], p_cats["3_補正前・補正後ともに非有意"], p_cats["4_判定不能"], "BH(primary_13 / P06_2)", "補正前p最小はP07のp=0.0714であり、補正前から有意仮説なし。"))
    # Codex K-R3.4 (90 vector specs)
    kr34_cats = Counter(_classify(_f(r["p_value"]), _f(r["q_value"])) for r in kr34)
    summary_groups.append(("Codex K-R3.4 (ベクトル90仕様)", "p・q両方記録", len(kr34), kr34_cats["1_補正前・補正後ともに有意"], kr34_cats["2_補正前のみ有意"], kr34_cats["3_補正前・補正後ともに非有意"], kr34_cats["4_判定不能"], "BH(90)", "90仕様中7仕様でp<0.05だが全件q>=0.3278かつ効果<MDE80。"))
    # Codex KN3 / KN4 / KN4C (result_master)
    for ver, label, corr_note in [
        ("KN3", "Codex K-N3 (107仕様)", "BH(2〜22)"),
        ("KN4", "Codex K-N4 修正前 (183仕様)", "BH(12〜36) / Holm"),
        ("KN4C", "Codex K-N4-Correction (260行: 推論別含む)", "Holm(4〜30) / BH(56〜64)"),
    ]:
        sub = [r for r in arm if r["version"] == ver]
        c = Counter(_classify(_f(r["p"]), _f(r["q"]), undet=(_f(r["p"]) is None and _f(r["q"]) is None)) for r in sub)
        # Note: in KN4C, multiway/game rows without q have q=None so _classify puts p<0.05 into 2_補正前のみ有意; separate additive rows with q
        if ver == "KN4C":
            sub_q = [r for r in sub if _f(r["q"]) is not None]
            cq = Counter(_classify(_f(r["p"]), _f(r["q"])) for r in sub_q)
            summary_groups.append((f"{label} [q算出済行のみ]", "p・q両方記録", len(sub_q), cq["1_補正前・補正後ともに有意"], cq["2_補正前のみ有意"], cq["3_補正前・補正後ともに非有意"], cq["4_判定不能"], corr_note, "coverage家族30のHolm補正により、additiveでp<0.05の8仕様がq>=0.25へ移行。"))
        else:
            summary_groups.append((label, "p・q両方記録", len(sub), c["1_補正前・補正後ともに有意"], c["2_補正前のみ有意"], c["3_補正前・補正後ともに非有意"], c["4_判定不能"], corr_note, "K-N3では3仕様、K-N4修正前では2仕様がp<0.05かつq>=0.05。"))
    # Gemini 14
    g_cats = Counter(r["evaluation_category"] for r in indiv_rows if r["track"] == "Gemini")
    summary_groups.append(("Gemini 独立研究 (14仮説)", "p・q両方記録(主要7検定族)", sum(g_cats.values()), g_cats["1_補正前・補正後ともに有意"], g_cats["2_補正前のみ有意"], g_cats["3_補正前・補正後ともに非有意"], g_cats["4_判定不能"], "BH(7)", "G-H06とG-H08の初球Swingのみp<0.05かつq<0.05。"))

    comp_path = GEMINI_OUT / "G_Pre_vs_Post_Correction_Comparison_20261231.csv"
    with comp_path.open("w", newline="") as fp:
        w = csv.writer(fp)
        w.writerow(["track_or_phase", "p_availability", "total_items", "cat1_both_sig", "cat2_pre_only_sig", "cat3_both_nonsig", "cat4_undetermined", "correction_and_family", "key_observation"])
        for row in summary_groups:
            w.writerow(row)

    print("WROTE:", indiv_path.name, f"({len(indiv_rows)} rows)")
    print("WROTE:", pre_only_path.name, f"({len(pre_only_rows)} rows)")
    print("WROTE:", comp_path.name, f"({len(summary_groups)} rows)")


if __name__ == "__main__":
    main()
