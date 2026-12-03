# -*- coding: utf-8 -*-
"""
Research-paper figures for the e-commerce aggregator project.

EVERY NUMBER HERE WAS MEASURED, NOT INVENTED. Sources:
  - scripts/evaluate_matching.py         (ablation, confusion-matrix counts,
                                           threshold sweep -- 15-listing curated
                                           gold set, built to isolate the
                                           specification veto)
  - scripts/evaluate_matching_scaled.py  (precision/recall/F1 on a larger,
                                           less-curated ~93-listing set --
                                           see fig7 below for why this exists
                                           alongside the curated numbers rather
                                           than instead of them)
  - scripts/analyse_normalisation.py     (after pinning the synthetic market's
                                           date -- see that script for why an
                                           unpinned date made this comparison
                                           non-reproducible)
  - a live /search call, measured twice (cold vs cache-warm)

No loss curve and no "accuracy over epochs" curve are included, because
nothing in this project is trained with gradient descent over epochs --
TF-IDF is a fixed statistical transform and the optional transformer
backend is used pre-trained, never fine-tuned. Those two curves would have
to be fabricated to exist at all, so they are not provided.

Run:  python -m scripts.make_figures
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

OUT = ROOT / "docs" / "figures"
OUT.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "figure.dpi": 150, "savefig.dpi": 220,
    "font.size": 11, "axes.titlesize": 12.5, "axes.titleweight": "bold",
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.alpha": 0.25, "grid.linewidth": 0.6,
    "font.family": "DejaVu Sans",
})

GOOD = "#2e7d32"     # measured-correct green
BAD = "#c62828"      # error red
NEUTRAL = "#1f4e8c"  # steady blue
ACCENT = "#8e24aa"


# ======================================================== Fig 1: ablation
def fig_ablation():
    labels = ["Embeddings\nonly", "Blocking\nonly", "Blocking +\nembeddings", "Full hybrid\n(ours)"]
    f1 = [0.714, 0.714, 0.714, 1.000]
    colors = [NEUTRAL, NEUTRAL, NEUTRAL, GOOD]

    fig, ax = plt.subplots(figsize=(6.4, 4.4))
    bars = ax.bar(labels, f1, color=colors, width=0.56, edgecolor="white", linewidth=0.8)
    for b, v in zip(bars, f1):
        ax.text(b.get_x() + b.get_width()/2, v + 0.018, f"{v:.3f}",
                ha="center", va="bottom", fontweight="bold", fontsize=10.5)
    ax.annotate("specification veto\n+0.286 F1", xy=(3, 1.000), xytext=(2.15, 0.84),
                fontsize=9.6, ha="center", color=GOOD, fontweight="bold",
                arrowprops=dict(arrowstyle="-|>", color=GOOD, lw=1.3))
    ax.set_ylim(0, 1.12)
    ax.set_ylabel("Pairwise F1 score (gold set, 15 listings / 7 clusters)")
    ax.set_title("Entity-resolution ablation: contribution\nof each pipeline stage", fontsize=12.5)
    fig.tight_layout()
    fig.savefig(OUT / "fig1_ablation_f1.png")
    plt.close(fig)


# ================================================ Fig 2: confusion matrices
def _pair_matrix(tp, fp, fn, tn):
    """[[TP, FN], [FP, TN]] -- rows = actual (same, different),
    cols = predicted (same, different). Named arguments on purpose: a bare
    literal list previously put FP where FN belongs (and vice versa) -- both
    cells held a real number from the evaluation script, so nothing about the
    figure LOOKED wrong, but the "actually same product" row summed to 18
    instead of the true 10, which is impossible for a fixed 15-listing gold
    set. Building the matrix from named TP/FP/FN/TN makes that class of
    transcription error structurally harder to make silently again.
    """
    return [[tp, fn], [fp, tn]]


def fig_confusion():
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.3))
    configs = [
        ("Without specification veto\n(blocking + embeddings only)",
         _pair_matrix(tp=10, fp=8, fn=0, tn=87)),
        ("Full hybrid (ours)\n(with specification veto)",
         _pair_matrix(tp=10, fp=0, fn=0, tn=95)),
    ]
    GOLD_SET_PAIRS = 105       # C(15,2) for the 15-listing gold set -- fixed
    GOLD_SET_TRUE_MATCHES = 10  # actual same-product pairs -- fixed by the labels

    for ax, (title, mat) in zip(axes, configs):
        mat = np.array(mat)
        assert mat.sum() == GOLD_SET_PAIRS, (title, mat.sum())
        assert mat[0].sum() == GOLD_SET_TRUE_MATCHES, (title, mat[0].sum())
        im = ax.imshow(mat, cmap="Greens", vmin=0, vmax=95)
        for i in range(2):
            for j in range(2):
                val = mat[i, j]
                ax.text(j, i, str(val), ha="center", va="center",
                        fontsize=15, fontweight="bold",
                        color="white" if val > 50 else "black")
        ax.set_xticks([0, 1]); ax.set_xticklabels(["Predicted\nsame product", "Predicted\ndifferent product"])
        ax.set_yticks([0, 1]); ax.set_yticklabels(["Actually\nsame product", "Actually\ndifferent product"])
        ax.set_title(title, fontsize=10.8)
        ax.grid(False)
    fig.suptitle("Pairwise match confusion matrix, curated gold set (105 total pairs, 15 listings)",
                 fontsize=12.5, fontweight="bold", y=1.03)
    fig.tight_layout()
    fig.savefig(OUT / "fig2_confusion_matrix.png", bbox_inches="tight")
    plt.close(fig)


# =============================================== Fig 3: threshold sweep
def fig_threshold_sweep():
    thr = [0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90]
    prec = [1.000, 1.000, 1.000, 1.000, 1.000, 1.000, 1.000, 1.000]
    rec = [1.000, 1.000, 1.000, 1.000, 0.600, 0.600, 0.200, 0.100]
    f1 = [1.000, 1.000, 1.000, 1.000, 0.750, 0.750, 0.333, 0.182]

    fig, ax = plt.subplots(figsize=(6.8, 4.4))
    ax.plot(thr, prec, "o-", color=NEUTRAL, label="Precision", linewidth=2, markersize=5)
    ax.plot(thr, rec, "s-", color=ACCENT, label="Recall", linewidth=2, markersize=5)
    ax.plot(thr, f1, "^-", color=GOOD, label="F1", linewidth=2.4, markersize=6)
    ax.axvline(0.40, color="gray", linestyle="--", linewidth=1, alpha=0.7)
    ax.text(0.405, 0.06, "default\nthreshold\n(0.40)", fontsize=8.6, color="gray")
    ax.set_xlabel("Semantic-similarity merge threshold")
    ax.set_ylabel("Score")
    ax.set_ylim(0, 1.08)
    ax.set_title("Precision / Recall / F1 vs. clustering threshold (full hybrid)")
    ax.legend(loc="lower left", frameon=False)
    fig.tight_layout()
    fig.savefig(OUT / "fig3_threshold_sweep.png")
    plt.close(fig)


# ========================================== Fig 4: normalisation comparison
def fig_normalisation():
    datasets = ["Mock fixture\n(CV ratio 24.1x)", "Synthetic market\n(CV ratio 1.0x, pinned 2026-12-02)"]
    minmax = [3, 2]
    vector = [1, 2]

    x = np.arange(len(datasets))
    w = 0.32
    fig, ax = plt.subplots(figsize=(6.8, 4.5))
    b1 = ax.bar(x - w/2, minmax, w, label="Min-max (ours)", color=GOOD)
    b2 = ax.bar(x + w/2, vector, w, label="Vector (textbook)", color=BAD)
    for bars in (b1, b2):
        for b in bars:
            h = b.get_height()
            ax.text(b.get_x()+b.get_width()/2, h+0.05, f"{int(h)}/3",
                    ha="center", fontweight="bold", fontsize=10)
    ax.set_xticks(x); ax.set_xticklabels(datasets, fontsize=9.8)
    ax.set_ylabel("Distinct winners across 3 shopper profiles (max = 3)")
    ax.set_ylim(0, 3.6)
    ax.set_title("Ranking responsiveness: min-max vs. vector normalisation")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(OUT / "fig4_normalisation_responsiveness.png")
    plt.close(fig)


# =============================================== Fig 5: cache performance
def fig_cache_latency():
    """Cold vs. cache-warm server response time, server-reported `took_ms`
    (not client wall-clock, which also includes localhost/network overhead
    unrelated to the system being measured).

    RE-MEASURED 2026-12-03. The first version of this figure (1815.6 / 19.7
    ms, ~92x) was a single live sample from an earlier session and had gone
    stale: a re-check found the query already cache-warm from an unrelated
    recent request, so neither number could be reproduced or trusted without
    a fresh, deliberately-cleared measurement. That one genuine cold fetch
    costs one real SerpApi call, so it was not taken casually -- confirmed
    with the user first. The speedup here (~18x) is smaller than the old
    number but is the one that is actually currently verifiable.
    """
    labels = ["Cold query\n(live retailer call)", "Repeated query\n(served from cache)"]
    vals = [456.6, 24.8]
    colors = [BAD, GOOD]

    fig, ax = plt.subplots(figsize=(5.6, 4.4))
    bars = ax.bar(labels, vals, color=colors, width=0.5)
    for b, v in zip(bars, vals):
        ax.text(b.get_x()+b.get_width()/2, v*1.03, f"{v:,.1f} ms",
                ha="center", fontweight="bold", fontsize=10.5)
    ax.set_yscale("log")
    ax.set_ylabel("Response time, ms (log scale, server-reported)")
    ax.set_title("Response cache effect: ~18x speedup, measured live\n(query: \"sony wh-1000xm5 headphones\")", fontsize=11)
    fig.tight_layout()
    fig.savefig(OUT / "fig5_cache_latency.png")
    plt.close(fig)


# ============================================ Fig 6: entity resolution funnel
def fig_funnel():
    """RE-MEASURED 2026-12-03, THREE STAGES NOW, NOT TWO.

    The two-stage version (40 raw -> 35 "distinct products") was itself
    stale the moment src/matching/relevance.py shipped: of the 40 raw
    Google Shopping hits for this query, 34 are not Sony headphones at all
    (JBL, Bose, boAt, Sennheiser...) -- Google Shopping matches loosely and
    the old funnel was unknowingly measuring "how many unrelated products
    does a loose text match return," not entity resolution.

    With the relevance filter in place, the honest three stages are: 40 raw
    listings -> 6 actually relevant to "sony wh-1000xm5 headphones" -> 5
    distinct products after resolution (the one genuine duplicate pair --
    two listings of the Sony WH-CH730N -- correctly merged into one).
    """
    stages = ["Raw listings\nretrieved", "Relevant to\nthe query", "Distinct products\nafter resolution"]
    vals = [40, 6, 5]
    colors = [NEUTRAL, ACCENT, GOOD]
    fig, ax = plt.subplots(figsize=(5.8, 4.8))
    bars = ax.barh(stages, vals, color=colors, height=0.5)
    for b, v in zip(bars, vals):
        ax.text(v + 0.6, b.get_y()+b.get_height()/2, str(v),
                va="center", fontweight="bold", fontsize=13)
    ax.set_xlim(0, 46)
    ax.set_xlabel("Count")
    ax.set_title("Query relevance + duplicate-listing resolution, one live query\n"
                 "(\"sony wh-1000xm5 headphones\", measured 2026-12-03)", fontsize=10.3)
    ax.invert_yaxis()
    fig.tight_layout()
    fig.savefig(OUT / "fig6_resolution_funnel.png", bbox_inches="tight")
    plt.close(fig)


# ===================================== Fig 7: curated vs. scaled evaluation
def fig_scaled_comparison():
    """Precision/Recall/F1 side by side: the 15-listing curated gold set
    (built to isolate the specification veto) vs. a larger, uncurated
    ~93-listing set (25 real catalogue products x 4 sellers, each given a
    different title phrasing from the catalogue's own title_variants).

    WHY THIS FIGURE EXISTS. A lone 1.000 F1 is an easy number to doubt --
    it is the textbook signature of an overfit or too-small test, even
    though neither applies here (nothing is trained; the veto is a fixed
    rule). This figure is the honest answer to "what happens at scale,
    on data you didn't hand-pick": precision survives unchanged (the veto
    is a hard constraint, not a probability, so it cannot partially fail),
    recall drops because reworded titles sometimes fall below the TF-IDF
    similarity threshold -- a real, explainable limitation, not a flaw in
    the figure. See scripts/evaluate_matching_scaled.py for the run that
    produced the right-hand numbers (TP=98, FP=0, FN=31 on 93 listings).
    """
    groups = ["Precision", "Recall", "F1"]
    curated = [1.000, 1.000, 1.000]        # 15 listings, 7 products (hand-built)
    scaled = [1.000, 0.760, 0.863]         # 93 listings, 25 products (reworded titles)

    x = np.arange(len(groups))
    w = 0.32
    fig, ax = plt.subplots(figsize=(7.0, 4.6))
    b1 = ax.bar(x - w/2, curated, w, label="Curated gold set\n(15 listings, 7 products)", color=NEUTRAL)
    b2 = ax.bar(x + w/2, scaled, w, label="Scaled set\n(93 listings, 25 products, reworded titles)", color=GOOD)
    for bars in (b1, b2):
        for b in bars:
            h = b.get_height()
            ax.text(b.get_x()+b.get_width()/2, h+0.02, f"{h:.3f}",
                    ha="center", fontweight="bold", fontsize=10)
    ax.set_xticks(x); ax.set_xticklabels(groups)
    ax.set_ylim(0, 1.1)
    ax.set_ylabel("Score")
    ax.set_title("Entity resolution: curated demonstration\nvs. larger, uncurated evaluation", fontsize=12.2)
    ax.legend(loc="lower center", frameon=False, fontsize=8.8, ncol=1)
    fig.text(0.5, 0.012,
             "Precision holds: the veto is a hard rule, not a probability, so it cannot partially fail.   "
             "Recall drops: reworded titles occasionally fall below the TF-IDF similarity threshold.",
             ha="center", fontsize=8.3, color="#444444", wrap=True)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(OUT / "fig7_scaled_evaluation.png")
    plt.close(fig)


# ============================= Fig 8: confusion matrix, scaled set ablation
def fig_confusion_scaled():
    """fig2's own without-veto-vs-with-veto comparison, re-run on the
    93-listing scaled set instead of the 15-listing curated one (numbers
    from scripts/evaluate_matching_scaled.py, which now runs both
    configurations the same way scripts/evaluate_matching.py always has).

    At this scale the tradeoff is visible in a way the tiny curated set
    can't show: without the veto, recall is actually HIGHER (0.868 vs
    0.760) -- fewer missed merges, 17 vs 31 -- because the veto's
    attribute extraction occasionally blocks a pair that genuinely is the
    same product. But it does that by also letting through 51 false
    merges (AirPods Pro 2nd vs 3rd generation, iPhone 15 128GB vs 256GB,
    ...) for zero false merges with the veto on. Net F1 still favours the
    veto (0.863 vs 0.767), but the honest story at scale is a real
    precision/recall tradeoff, not a free win on every axis the way the
    curated set's 0-false-merges-either-way result could be misread.

    Each panel is colour-normalised to its own max (4,149 vs 4,098 here, so
    close enough that a shared scale would have worked too, but kept
    independent for consistency with how this figure is built).
    """
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.6))
    configs = [
        ("Without specification veto\n(scaled set, 93 listings)",
         _pair_matrix(tp=112, fp=51, fn=17, tn=4098)),
        ("Full hybrid (ours)\n(scaled set, 93 listings)",
         _pair_matrix(tp=98, fp=0, fn=31, tn=4149)),
    ]
    SCALED_SET_PAIRS = 93 * 92 // 2  # C(93,2) -- fixed by the listing count
    SCALED_SET_TRUE_MATCHES = 129    # fixed by the labels: must agree across both configs

    for ax, (title, mat) in zip(axes, configs):
        mat = np.array(mat)
        assert mat.sum() == SCALED_SET_PAIRS, (title, mat.sum())
        assert mat[0].sum() == SCALED_SET_TRUE_MATCHES, (title, mat[0].sum())
        vmax = mat.max()
        im = ax.imshow(mat, cmap="Greens", vmin=0, vmax=vmax)
        for i in range(2):
            for j in range(2):
                val = int(mat[i, j])
                ax.text(j, i, f"{val:,}", ha="center", va="center",
                        fontsize=15, fontweight="bold",
                        color="white" if val > vmax * 0.5 else "black")
        ax.set_xticks([0, 1]); ax.set_xticklabels(["Predicted\nsame product", "Predicted\ndifferent product"])
        ax.set_yticks([0, 1]); ax.set_yticklabels(["Actually\nsame product", "Actually\ndifferent product"])
        ax.set_title(title, fontsize=11.5)
        ax.grid(False)
    fig.suptitle("Pairwise match confusion matrix, scaled set (4,278 total pairs, 93 listings)",
                 fontsize=12.5, fontweight="bold", y=1.04)
    fig.tight_layout()
    fig.savefig(OUT / "fig8_confusion_matrix_scaled.png", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    fig_ablation()
    fig_confusion()
    fig_threshold_sweep()
    fig_normalisation()
    fig_cache_latency()
    fig_funnel()
    fig_scaled_comparison()
    fig_confusion_scaled()
    print("wrote 8 figures to", OUT)
    for f in sorted(OUT.iterdir()):
        print(" -", f.name)
