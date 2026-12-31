"""Generate summary figures fig4-fig6 strictly from saved JSON metrics (no model training/testing)."""
from __future__ import annotations

import json
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib_cache")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
FIG_DIR = OUT / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)


def main() -> None:
    emp = json.loads((OUT / "g_empirical_metrics_2026train_v1.json").read_text())
    cor = json.loads((OUT / "g_correction_metrics_v1.json").read_text())
    cf = json.loads((OUT / "g_correction_final_metrics_v1.json").read_text())
    rvi = json.loads((OUT / "g_review_integration_metrics_v1.json").read_text())

    # Fig 4: 5-seed DL LogLoss comparison (Forward Split y_reach & GroupKFold y_reach / a_fps)
    dl_fwd = cor["forward_dl_and_cka"]["summary"]
    dl_gkf_r = emp["dl_y_reach"]["summary"]
    dl_gkf_f = emp["dl_a_first_pitch_swing"]["summary"]

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    models_fwd = ["M02 (MLP S+X)", "M05_GRU", "M05_TRF", "M06_NonPad_Shuf"]
    vals_fwd = [
        dl_fwd["ll_m02"]["mean"],
        dl_fwd["ll_m05_gru"]["mean"],
        dl_fwd["ll_m05_trf"]["mean"],
        dl_fwd["ll_m06_nonpad_shuf"]["mean"],
    ]
    errs_fwd = [
        dl_fwd["ll_m02"]["std"],
        dl_fwd["ll_m05_gru"]["std"],
        dl_fwd["ll_m05_trf"]["std"],
        dl_fwd["ll_m06_nonpad_shuf"]["std"],
    ]
    x = np.arange(len(models_fwd))
    axes[0].bar(x, vals_fwd, yerr=errs_fwd, capsize=4, color=["#7f7f7f", "#386cb0", "#1b9e77", "#d95f02"], alpha=0.85)
    axes[0].set_ylim(0.618, 0.623)
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(models_fwd, rotation=15, fontsize=8)
    axes[0].set_ylabel("OOF / Forward Test LogLoss")
    axes[0].set_title("Forward Split (551G) y_reach LogLoss (5 Seeds)\n[Diff M05_TRF - M06 = -0.00046]")

    models_gkf = ["M00 (HistGB)", "M02 (MLP)", "M05_GRU", "M05_TRF", "M06_Shuf"]
    vals_fps = [
        dl_gkf_f["ll_m00"]["mean"],
        dl_gkf_f["ll_m02"]["mean"],
        dl_gkf_f["ll_m05_gru"]["mean"],
        dl_gkf_f["ll_m05_trf"]["mean"],
        dl_gkf_f["ll_m06_shuf"]["mean"],
    ]
    errs_fps = [
        dl_gkf_f["ll_m00"]["std"],
        dl_gkf_f["ll_m02"]["std"],
        dl_gkf_f["ll_m05_gru"]["std"],
        dl_gkf_f["ll_m05_trf"]["std"],
        dl_gkf_f["ll_m06_shuf"]["std"],
    ]
    x2 = np.arange(len(models_gkf))
    axes[1].bar(x2, vals_fps, yerr=errs_fps, capsize=4, color=["#4daf4a", "#7f7f7f", "#386cb0", "#1b9e77", "#d95f02"], alpha=0.85)
    axes[1].set_ylim(0.622, 0.627)
    axes[1].set_xticks(x2)
    axes[1].set_xticklabels(models_gkf, rotation=15, fontsize=8)
    axes[1].set_ylabel("OOF LogLoss")
    axes[1].set_title("GroupKFold (1,377G) a_first_pitch_swing (5 Seeds)\n[M05_TRF vs M00 = -0.00009; Not Momentum Proof]")
    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig4_dl_model_comparison.png", dpi=150)
    plt.close()

    # Fig 5: 2,000-rep Synthetic Calibration Summary (FPR & Coverage)
    mc = cf["mc_calibration_2000rep"]
    cr1 = rvi["cr1_calibration_2000rep"]
    conds = ["S01 Null\n(Boot 300G)", "S01 Null\n(CR1 300G)", "S10 Fatigue\n(Boot 60G)", "S09 DayForm\n(Boot 60G)", "S02 True\n(Boot 300G)"]
    rates = [
        mc["S01_null_600g"]["fpr_or_power_boot_alpha05"] * 100,
        cr1["fpr_cr1_alpha05"] * 100,
        mc["S10_fatigue_120g"]["fpr_or_power_boot_alpha05"] * 100,
        mc["S09_dayform_120g"]["fpr_or_power_boot_alpha05"] * 100,
        mc["S02_short_true_600g"]["fpr_or_power_boot_alpha05"] * 100,
    ]
    colors = ["#e41a1c", "#1b9e77", "#ff7f00", "#984ea3", "#386cb0"]
    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    xb = np.arange(len(conds))
    ax.bar(xb, rates, color=colors, alpha=0.85)
    ax.axhline(5.0, color="black", linestyle="--", lw=1, label="Nominal 5% alpha")
    ax.axhline(7.0, color="red", linestyle=":", lw=1.2, label="Codex 7.0% Wilson Upper Limit")
    ax.set_xticks(xb)
    ax.set_xticklabels(conds, fontsize=9)
    ax.set_ylabel("Rejection Rate (%) [FPR on Null / Power on S02]")
    ax.set_title("2,000-Rep Synthetic Calibration: CR1 (4.35%, Wilson Upper 5.33%) vs Boot & S09 Confounding")
    ax.legend(fontsize=8)
    for i, v in enumerate(rates):
        ax.text(i, v + 1.5, f"{v:.1f}%", ha="center", fontsize=8)
    ax.set_ylim(0, 112)
    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig5_mc_calibration_summary.png", dpi=150)
    plt.close()

    # Fig 6: G-H10 Local Projections h=1..5 on y_re24
    lp = emp["dml_and_lp"]["gh10_local_projections"]
    hs = [1, 2, 3, 4, 5]
    betas = [lp[f"h{h}"]["beta"] for h in hs]
    ns = [lp[f"h{h}"]["n"] for h in hs]
    fig, ax = plt.subplots(figsize=(7.5, 4.0))
    ax.plot(hs, betas, marker="o", lw=2, color="#386cb0")
    ax.axhline(0.0, color="black", linestyle="--", lw=1)
    for h, b, n_obs in zip(hs, betas, ns):
        ax.text(h, b + 0.0025, f"{b:+.4f}\n(n={n_obs:,})", ha="center", fontsize=8)
    ax.set_xticks(hs)
    ax.set_xlabel("Horizon h (Completed PAs in Same Half-Inning)")
    ax.set_ylabel("Local Projection Beta (y_re24 Residual)")
    ax.set_title("G-H10 Local Projections (2026_train 1,377G): No Persistent Decay Curve")
    ax.set_ylim(-0.015, 0.055)
    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig6_gh10_local_projections.png", dpi=150)
    plt.close()
    print("Generated fig4, fig5, fig6 cleanly.")


if __name__ == "__main__":
    main()
