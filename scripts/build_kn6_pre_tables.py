"""Build K_N6_Pre_Unified_Hypothesis_Assessment.csv from research_shared/HYPOTHESIS_REGISTRY.csv and Gemini ledger."""
from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHARED_REG = Path("/Users/tenyu/未来想像プロジェクト/research_shared/HYPOTHESIS_REGISTRY.csv")
OUT_CSV = ROOT / "output/K_N6_Pre_Unified_Hypothesis_Assessment.csv"


def classify_codex_row(row: dict) -> tuple[str, str, str, str, str]:
    hid = row["hypothesis_id"]
    status = row["status"]
    track = row["research_track"]

    if hid in {"F10", "F20", "F21", "F26", "F27"}:
        return (
            "探索的な支持候補",
            status,
            "要独立確認（F26/F27はJで未再現、F21は球速系譜と分離）",
            "不可（探索のみ）",
            "第1・3層（注記付）",
        )
    if hid in {"F09", "F17", "F30", "F31", "F32", "P09", "P11"} or "不足" in status or "insufficient" in status:
        return (
            "測定/検出力不足による判定不能",
            status,
            "支持域・選択集合・標本数不足の解消",
            "不可",
            "不可（設計注記のみ）",
        )
    if hid in {"A05", "A06", "B01", "C01", "D01", "D02", "D01-HR"} or status in {"主要", "優先探索", "優先探索（独自枝）"}:
        return (
            "独立確認待ち",
            status,
            "K-N5-Blind-QA及び2023-2025未使用年度での確認",
            "保留（確認結果待ち）",
            "第1・3層（探索・保留表記）",
        )
    if hid in {"P07", "P10", "P10~2", "BQ05", "BQ08", "PQ02", "PQ08", "PQ11", "PQ12"}:
        return (
            "限定的な関連",
            status,
            "球速除外・選択バイアス分離・独立年度再現",
            "保留",
            "第1・2層（探索のみ）",
        )
    if track == "Codex K-N0":
        return (
            "独立確認待ち",
            status,
            "K-N5独立確認またはK-N4-Correction照合",
            "保留",
            "第1・3層（保留表記）",
        )
    return (
        "明確な関連未確認",
        status,
        "2026学習区画では主要改善未確認（独立確認は別枠）",
        "不可",
        "第1・3層（陰性結果として表示）",
    )


GEMINI_ROWS = [
    ("G-H01", "Gemini", "Q1;Q5", "精密状態・負荷統制下でのRE24残差の過剰持続性", "y_re24; y_reach", "y_re24(+0.0044); y_reach(+0.0069)", "無方向/微正", "+0.0044 / +0.0069", "CR1 p=0.6774 / 0.4757; q_bh=0.790 / 0.666", "十分(456G必要 vs 1,032G)", "高(前方DML)", "非独立(2026_train)", "明確な関連未確認", "2026_train 59,413PA CR1", "陰性確認(G-Validation)", "不可(非採用)", "第3層(陰性結果)"),
    ("G-H02", "Gemini", "Q2;Q4", "予想外度(Z-p)のRE24統制後の追加勾配", "y_re24", "y_re24(+0.0068)", "微正", "+0.0068", "perm_p=0.706", "中", "中(OOF Z-p)", "非独立(2026_train)", "明確な関連未確認", "2026_train 79,235PA", "K-N4 U指標と照合", "不可", "第1・3層"),
    ("G-H03", "Gemini", "Q3", "高LI閾値での発生条件逆算と凍結確認", "RE24残差; 行動A", "未実行(G-H01帰無のため保留)", "未定", "NA", "NA", "要検証", "設計済", "未実行", "独立確認待ち", "G_Analysis_Design_v2", "G-Validation枠外(探索)", "不可", "不可"),
    ("G-H04", "Gemini", "Q2;Q3;Q6", "連続性・Hawkesクラスター臨界発生", "行動A; 出塁", "未実行(event_timestamp_utc不足)", "未定", "NA", "NA", "要検証", "データ不足", "未実行", "測定不足による判定不能", "G_Data_Audit_Report_v1", "K-N1時刻データ待ち", "不可", "不可"),
    ("G-H05", "Gemini", "Q8", "投手交代を跨ぐ後続リリーフへの波及", "y_reach; y_re24; fps", "y_reach(-0.0186); y_re24(-0.0390)", "微負", "-0.0186 / -0.0390", "Boot CI [-0.0527, +0.0196]; p=0.313; q_bh=0.630", "中(n=2,400)", "中(交代選択A7残存)", "非独立(2026_train)", "明確な関連未確認", "2026_train 2,400交代", "選択集合解明後に再検討", "不可", "第3層(陰性結果)"),
    ("G-H06", "Gemini", "Q7;Q8", "ピンチ脱出後の次攻撃先頭打者の初球Swing・出塁", "a_fps_strict; y_reach", "a_fps_strict(-2.534pp); y_reach(+0.881pp)", "行動:負 / 結果:無", "-2.534pp / +0.881pp", "CR1 CI [-4.352, -0.716pp] p=0.00636 q=0.02225; y_reach p=0.360 q=0.630", "1,032Gで50-60%(必要下限2,135G)", "中(対照定義がCodexと異なる)", "非独立(2026_train)", "限定的な関連", "2026_train 12,496PA CR1", "2023-2025 (>=2,135G)で独立確認", "保留(行動のみ候補)", "第1・3層(探索表示)"),
    ("G-H07", "Gemini", "Q7;Q8", "投手の配球固定下での打線内伝播", "次打者行動A", "未実行(媒介調整バイアス懸念により保留)", "未定", "NA", "NA", "要検証", "媒介バイアス", "未実行", "識別不能", "G_Identification_Review_v1", "識別設計見直し", "不可", "不可"),
    ("G-H08", "Gemini", "Q7", "同半回過去3PA RE24平均と厳格初球Swingの関連", "a_fps_strict", "a_fps_strict(+1.182pp / 1SD)", "正(行動のみ)", "+0.0351/点 (+1.182pp/1SD)", "CR1 CI [+0.548, +1.816pp/1SD] p=0.000265 q=0.00185", "十分(485G下限 vs 1,032G)", "S09当日調子A2と分離不可", "非独立(2026_train)", "限定的な関連", "2026_train 58,770PA CR1", "2023-2025独立確認(ただしA2交絡注記)", "保留(行動のみ候補)", "第1・3層(探索表示)"),
    ("G-H09", "Gemini", "Q7;Q9", "過剰反応 vs 合理的ベイズ適応の期待利得識別", "期待利得変化", "未実行(行動は動くが結果不変)", "未定", "NA", "NA", "要検証", "設計済", "未実行", "独立確認待ち", "G_Hypothesis_Ledger_v2", "G-H08再現後に期待利得評価", "不可", "不可"),
    ("G-H10", "Gemini", "Q5;Q6", "Local Projections h=1..5 減衰曲線", "y_re24残差", "h1:+0.0024 .. h5:-0.0039", "無持続", "+0.0024..-0.0039", "持続曲線なし", "十分(h1=79,235)", "中(打ち切りあり)", "非独立(2026_train)", "明確な関連未確認", "2026_train LP", "陰性確認", "不可", "第3層(図表あり)"),
    ("G-H11", "Gemini", "Q6", "増幅と臨界反転(消失との区別)", "状態遷移符号", "未実行(G-H01/H10帰無のため保留)", "未定", "NA", "NA", "要検証", "条件不足", "未実行", "識別不能", "G_Hypothesis_Ledger_v2", "基礎持続確認後に検討", "不可", "不可"),
    ("G-H12", "Gemini", "Q1;Q9", "投球判定境界(1.0in)での次打席波及(3-2カウント)", "y_reach; y_re24; fps", "next_pa y_reach(-0.43pp)", "判定不能", "-0.0043", "CI [-0.0915, +0.0828] p=0.922 q=0.922", "不足(MDE=12.42pp; 必要8,479G)", "高(3-2境界)", "非独立(2026_train)", "検出力不足による判定不能", "G_H12_CountMatched + Q22-26", "打球境界指標/複数年統合待ち", "不可", "第3層(判定不能区間)"),
    ("G-H13", "Gemini", "Q10", "DL潜在空間における同状態・異履歴の方向分離", "y_reach; fps; R_pos", "TRF-Shuf=-0.00046; delta_R=-0.0028", "極微小/無差", "-0.00046 / delta_R=-0.0028", "5シードCKA=0.9031; 未来残差R2=-0.00078", "十分(103,692PA)", "高(前方分割+非PadM06)", "非独立(2026_train)", "明確な関連未確認", "G_Empirical + G_Correction", "流れ指標不採用(D-08)", "不可(流れ指標不適)", "第2層(記述表現のみ)"),
    ("G-H14", "Gemini", "Q6;Q10", "潜在ベクトル軌跡の移動・転換と流れ動態", "軌跡ステップ; 方向", "交代・状態遷移に対応、未来予測なし", "記述のみ", "NA", "未来残差R2~0", "十分", "状態S混在", "非独立(2026_train)", "明確な関連未確認", "G_Review_Integration_Report", "流れ指標不採用(D-08)", "不可(流れ指標不適)", "第2層(記述表現のみ)"),
]


def main() -> None:
    rows_out = []
    with SHARED_REG.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            prov, raw_st, next_chk, form_elig, viz_elig = classify_codex_row(r)
            rows_out.append(
                [
                    r["hypothesis_id"],
                    r["research_track"],
                    r["shared_comparison_id"] or r["parent_hypothesis_id"] or "-",
                    r["hypothesis"],
                    r["exposure"],
                    r["outcome"],
                    "既存台帳参照",
                    raw_st,
                    "stage2台帳参照(未計算/保留含む)",
                    "Pre-16/24参照",
                    r["comparator"],
                    "非独立(2026探索)または未実行",
                    prov,
                    r["source"],
                    next_chk,
                    form_elig,
                    viz_elig,
                ]
            )

    for g in GEMINI_ROWS:
        rows_out.append(list(g))

    header = [
        "hypothesis_id",
        "research_track",
        "research_question_or_link",
        "original_hypothesis",
        "derived_specs_or_exposure",
        "corresponding_outcome",
        "direction",
        "effect_size_or_status",
        "uncertainty",
        "statistical_power",
        "comparability",
        "independence",
        "provisional_answer",
        "evidence_basis",
        "next_required_check",
        "formula_eligibility",
        "visualization_eligibility",
    ]
    with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows_out)
    print(f"Wrote {len(rows_out)} rows to {OUT_CSV}")


if __name__ == "__main__":
    main()
