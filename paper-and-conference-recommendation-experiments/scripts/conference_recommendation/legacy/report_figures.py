"""Publication-style sensitivity plots from saved CV artifacts; no inference runs."""
import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path
from typing import Optional


def render_sensitivity(artifacts, target_dir):
    """Return image/vector/data paths. A venv may use its base Python for plotting."""
    available = {backend: {key: bundle["analysis"][key] for key in ("tuning_id", "best_operating_point", "sensitivity")}
                 for backend, bundle in artifacts.items() if bundle.get("analysis")}
    if not available:
        return None
    target_dir = Path(target_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    source = target_dir / "sensitivity_source.json"
    source.write_text(json.dumps(available, ensure_ascii=False), encoding="utf-8")
    try:
        import matplotlib
    except ImportError:
        base_python = getattr(sys, "_base_executable", sys.executable)
        if Path(base_python).resolve() == Path(sys.executable).resolve():
            raise RuntimeError("Sensitivity figures require matplotlib. Install it in the report Python environment.")
        subprocess.run([base_python, str(Path(__file__).resolve()), str(source), str(target_dir)], check=True)
    else:
        _plot(available, target_dir)
    return {kind: target_dir / ("sensitivity_cv_hit3." + kind) for kind in ("png", "svg", "csv")}


def _plot(available, target_dir):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    colors = {"tfidf": "#176B91", "specter": "#9B4B0F", "bge-small": "#247854"}
    names = {"tfidf": "TF-IDF", "specter": "SPECTER", "bge-small": "BGE-small"}
    labels = {"k": r"Number of neighbors $k$", "tau": r"Problem threshold $\tau$", "kappa": r"Sigmoid slope $\kappa$"}
    parameters = ("k", "tau", "kappa")
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "svg.fonttype": "none", "savefig.facecolor": "white"})
    fig, axes = plt.subplots(len(available), 3, figsize=(15, 3.25 * len(available) + 1.2), squeeze=False)
    records = []
    for row, (backend, analysis) in enumerate(available.items()):
        best = analysis["best_operating_point"]
        color = colors.get(backend, "#176B91")
        for col, parameter in enumerate(parameters):
            ax = axes[row, col]
            points = sorted(analysis["sensitivity"][parameter], key=lambda r: r["value"])
            x = np.array([r["value"] for r in points])
            mean = np.array([r["cv"]["hit@3"] * 100 for r in points])
            std = np.array([r["cv"]["hit@3_std"] * 100 for r in points])
            ax.fill_between(x, mean - std, mean + std, color=color, alpha=.13, linewidth=0,
                            label="Mean ± 1 fold SD")
            ax.plot(x, mean, "o-", color=color, linewidth=2, markersize=4, label="CV mean")
            chosen = next(i for i, value in enumerate(x) if np.isclose(value, best[parameter]))
            ax.axvline(x[chosen], color=color, alpha=.45, linestyle="--", linewidth=1)
            ax.scatter(x[chosen], mean[chosen], marker="*", s=160, color="#B81F40",
                       edgecolors="white", linewidths=.7, zorder=5, label="Frozen choice from tuning")
            ax.annotate(f"{parameter}*={best[parameter]:g}\n{mean[chosen]:.2f}%",
                        (x[chosen], mean[chosen]), xytext=(-10 if chosen == len(x)-1 else 8, 14),
                        textcoords="offset points", ha="right" if chosen == len(x)-1 else "left",
                        fontsize=9, color="#8B1530")
            lower, upper = float(min(mean-std)), float(max(mean+std))
            pad = max(.7, (upper-lower)*.13)
            ax.set_ylim(lower-pad, upper+pad*2)
            ax.set_xticks(x)
            ax.tick_params(axis="x", labelsize=9)
            ax.set_xlabel(labels[parameter])
            ax.set_ylabel("Train CV Hit@3 (%)")
            ax.set_title(f"{names.get(backend, backend)} · {parameter}", loc="left", fontweight="bold", fontsize=11)
            ax.grid(axis="y", color="#D5DCE2", linewidth=.6, alpha=.8)
            ax.set_axisbelow(True)
            for point in points:
                records.append({"backend": backend, "parameter": parameter, "value": point["value"],
                                "cv_hit@3_mean": point["cv"]["hit@3"], "cv_hit@3_std": point["cv"]["hit@3_std"],
                                "frozen_choice": int(point["value"] == best[parameter]),
                                "tuning_id": analysis["tuning_id"]})
    handles, labels_legend = axes[0, 0].get_legend_handles_labels()
    fig.suptitle("One-dimensional sensitivity of Gated 5-Facet", x=.055, ha="left", fontsize=17, fontweight="bold", y=.995)
    fig.legend(handles, labels_legend, loc="upper center", bbox_to_anchor=(.53, .96), ncol=3, frameon=False)
    fig.text(.055, .012, "Train CV only · Other parameters and weights frozen per backend · Shading is fold SD, not a confidence interval · Panel-specific y-scales",
             color="#44515D", fontsize=9)
    fig.tight_layout(rect=(.02, .035, 1, .92))
    for suffix in ("png", "svg"):
        fig.savefig(target_dir / f"sensitivity_cv_hit3.{suffix}", dpi=220, bbox_inches="tight")
    plt.close(fig)
    with (target_dir / "sensitivity_cv_hit3.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def _save_figure(fig, target_dir: Path, stem: str, records: list) -> dict:
    """Save PNG, SVG and backing CSV for a figure."""
    import matplotlib.pyplot as plt

    for suffix in ("png", "svg"):
        fig.savefig(target_dir / f"{stem}.{suffix}", dpi=220, bbox_inches="tight")
    plt.close(fig)
    if records:
        with (target_dir / f"{stem}.csv").open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(records[0]))
            writer.writeheader()
            writer.writerows(records)
    return {kind: target_dir / f"{stem}.{kind}" for kind in ("png", "svg", "csv")}


def _load_backend_bundle(results_dir: Path, backend: str) -> dict:
    """Load available JSON artifacts for a backend ('bert' or 'specter2')."""
    tag = backend.replace("-", "_")
    bundle = {}
    for kind in ("test", "benchmark", "exp_d", "diagnostics"):
        p = results_dir / f"{kind}_{tag}.json"
        if p.exists():
            bundle[kind] = json.loads(p.read_text(encoding="utf-8"))
    return bundle


def _plot_fig1_encoder_comparison(bundles: dict, target_dir: Path):
    import matplotlib.pyplot as plt
    import numpy as np

    backends = [b for b in ("bert", "specter2") if "test" in bundles.get(b, {})]
    if not backends:
        return None
    b_labels = {"bert": "BERT (768d)", "specter2": "SPECTER2 (768d)"}
    methods = [
        ("Full-text (Temp-Softmax)", "fulltext", "temp_softmax", None),
        ("Equal-weight (Temp-Softmax)", "equal_weight_facet", "temp_softmax", None),
        ("Locked w* (Sum-kNN)", "weighted_facet_a", "sum_knn", None),
        ("Facet-First (Top-m)", None, None, "Facet-First"),
        ("Adaptive Fusion (beta*)", None, None, "Coverage-Aware Adaptive Fusion"),
    ]
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 4.6), sharey=False)
    x = np.arange(len(methods))
    width = 0.35 if len(backends) == 2 else 0.5
    records = []

    for bi, b in enumerate(backends):
        t_rows = {(r["ieee_method"], r["aggregation"]): r for r in bundles[b]["test"].get("ieee_rows", [])}
        ed_rows = bundles[b].get("exp_d", {}).get("exp_d3", {}).get("all_test_rows", [])
        hit3_vals, mrr_vals = [], []
        for label, im, agg, ed_prefix in methods:
            row = None
            if im is not None:
                row = t_rows.get((im, agg))
            else:
                for er in ed_rows:
                    if str(er.get("method", "")).startswith(ed_prefix):
                        row = er
                        break
            h3 = row["metrics"]["hit@3"] * 100.0 if row else np.nan
            mrr = row["metrics"]["mrr"] if row else np.nan
            hit3_vals.append(h3)
            mrr_vals.append(mrr)
            records.append({"backend": b, "method": label, "hit@3_pct": h3, "mrr": mrr})

        offset = (bi - (len(backends) - 1) / 2.0) * width
        color = "#176B91" if b == "bert" else "#9B4B0F"
        axes[0].bar(x + offset, hit3_vals, width, label=b_labels[b], color=color, alpha=0.9)
        axes[1].bar(x + offset, mrr_vals, width, label=b_labels[b], color=color, alpha=0.9)

    for ax, title, ylabel in zip(
        axes,
        ("Test Hit@3 (%) across Encoders", "Test MRR across Encoders"),
        ("Test Hit@3 (%)", "Test MRR"),
    ):
        ax.set_xticks(x)
        ax.set_xticklabels([m[0] for m in methods], rotation=20, ha="right", fontsize=9)
        ax.set_ylabel(ylabel)
        ax.set_title(title, loc="left", fontweight="bold")
        ax.grid(axis="y", color="#D5DCE2", linewidth=0.6, alpha=0.8)
        ax.set_axisbelow(True)
    axes[0].legend(frameon=False)
    fig.suptitle("Fig. 1: Conference Ranking across BERT and SPECTER2 (Locked Exp B Weights)", x=0.04, ha="left", fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    return _save_figure(fig, target_dir, "fig1_encoder_comparison", records)


def _plot_fig2_regime_decomposition(bundles: dict, target_dir: Path):
    import matplotlib.pyplot as plt
    import numpy as np

    backends = [b for b in ("bert", "specter2") if "exp_d" in bundles.get(b, {})]
    if not backends:
        return None
    b_labels = {"bert": "BERT", "specter2": "SPECTER2"}
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 4.5))
    records = []

    def _find_row(rows, prefix):
        return next((r for r in rows if str(r.get("method", "")).startswith(prefix)), None)

    # Panel A: Intra-Discipline vs Cross-Discipline (Delta Hit@3 pp vs Full-text)
    regimes = [("Intra-Discipline", "intra_discipline_ambiguous_subset"), ("Cross-Discipline", "cross_discipline_top3_subset")]
    x_a = np.arange(len(regimes))
    width = 0.18
    series_a = [
        ("Facet-First", "Facet-First"),
        ("Adaptive Fusion", "Coverage-Aware Adaptive Fusion"),
    ]
    idx = 0
    total_bars = len(backends) * len(series_a)
    for b in backends:
        ed3 = bundles[b]["exp_d"].get("exp_d3", {})
        for s_label, prefix in series_a:
            deltas = []
            for r_label, r_key in regimes:
                rows = ed3.get(r_key, {}).get("rows", [])
                ft = _find_row(rows, "Full-text")
                tg = _find_row(rows, prefix)
                d = (tg["metrics"]["hit@3"] - ft["metrics"]["hit@3"]) * 100.0 if (ft and tg) else 0.0
                deltas.append(d)
                records.append({"panel": "discipline", "backend": b, "method": s_label, "regime": r_label, "delta_hit3_pp": d})
            offset = (idx - (total_bars - 1) / 2.0) * width
            axes[0].bar(x_a + offset, deltas, width, label=f"{b_labels[b]} · {s_label}")
            idx += 1
    axes[0].axhline(0, color="#333333", linewidth=1)
    axes[0].set_xticks(x_a)
    axes[0].set_xticklabels([r[0] for r in regimes])
    axes[0].set_ylabel("Δ Hit@3 vs Full-text (pp)")
    axes[0].set_title("A. Intra- vs Cross-Discipline Regime", loc="left", fontweight="bold")
    axes[0].grid(axis="y", color="#D5DCE2", linewidth=0.6, alpha=0.8)
    axes[0].legend(fontsize=8, frameon=False)

    # Panel B: Head / Mid / Tail Tier Delta Hit@3 pp vs Full-text
    tiers = ["head", "mid", "tail"]
    x_b = np.arange(len(tiers))
    idx = 0
    for b in backends:
        t_rows = {(r["ieee_method"], r["aggregation"]): r for r in bundles[b].get("test", {}).get("ieee_rows", [])}
        ft_row = t_rows.get(("fulltext", "temp_softmax"))
        for m_label, im_key, agg_key in [("Equal-weight", "equal_weight_facet", "temp_softmax"), ("Locked w*", "weighted_facet_a", "sum_knn")]:
            tg_row = t_rows.get((im_key, agg_key))
            deltas = []
            for t in tiers:
                fh = ft_row["tier_metrics"][t]["hit@3"] if (ft_row and t in ft_row.get("tier_metrics", {})) else 0.0
                th = tg_row["tier_metrics"][t]["hit@3"] if (tg_row and t in tg_row.get("tier_metrics", {})) else 0.0
                d = (th - fh) * 100.0
                deltas.append(d)
                records.append({"panel": "tier", "backend": b, "method": m_label, "regime": t, "delta_hit3_pp": d})
            offset = (idx - (total_bars - 1) / 2.0) * width
            axes[1].bar(x_b + offset, deltas, width, label=f"{b_labels[b]} · {m_label}")
            idx += 1
    axes[1].axhline(0, color="#333333", linewidth=1)
    axes[1].set_xticks(x_b)
    axes[1].set_xticklabels(["Head (>=20)", "Mid (5-19)", "Tail (<=4)"])
    axes[1].set_ylabel("Δ Hit@3 vs Full-text (pp)")
    axes[1].set_title("B. Venue Scale Tier (Head / Mid / Tail)", loc="left", fontweight="bold")
    axes[1].grid(axis="y", color="#D5DCE2", linewidth=0.6, alpha=0.8)
    axes[1].legend(fontsize=8, frameon=False)

    fig.suptitle("Fig. 2: When 5 Facets Help vs Degrade (Δ Hit@3 vs Full-text)", x=0.04, ha="left", fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    return _save_figure(fig, target_dir, "fig2_regime_decomposition", records)


def _plot_fig3_info_loss_bridge(bundles: dict, target_dir: Path):
    import matplotlib.pyplot as plt
    import numpy as np

    backends = [b for b in ("bert", "specter2") if "diagnostics" in bundles.get(b, {})]
    if not backends:
        return None
    stages = [
        ("Title+Abstract\nFull-text", "title_abstract_fulltext"),
        ("Concat-5-Facets\nFull-text", "concat_5facets_temp_softmax"),
        ("Facet-First\n(Locked w*)", "facet_first_locked_w"),
    ]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.4))
    x = np.arange(len(stages))
    records = []
    for b in backends:
        c5 = bundles[b]["diagnostics"]["concat_5facets"]
        hit3 = [c5[k]["metrics"]["hit@3"] * 100.0 for _, k in stages]
        mrr = [c5[k]["metrics"]["mrr"] for _, k in stages]
        color = "#176B91" if b == "bert" else "#9B4B0F"
        axes[0].plot(x, hit3, "o-", linewidth=2.2, markersize=7, color=color, label=b.upper())
        axes[1].plot(x, mrr, "o-", linewidth=2.2, markersize=7, color=color, label=b.upper())
        for (lbl, _), h3, m in zip(stages, hit3, mrr):
            records.append({"backend": b, "stage": lbl.replace("\n", " "), "hit@3_pct": h3, "mrr": m})

    for ax, ylabel, title in zip(
        axes,
        ("Test Hit@3 (%)", "Test MRR"),
        ("A. Test Hit@3 Bridge", "B. Test MRR Bridge"),
    ):
        ax.set_xticks(x)
        ax.set_xticklabels([s[0] for s in stages])
        ax.set_ylabel(ylabel)
        ax.set_title(title, loc="left", fontweight="bold")
        ax.grid(axis="y", color="#D5DCE2", linewidth=0.6, alpha=0.8)
        ax.legend(frameon=False)
    fig.suptitle("Fig. 3: Information-Loss vs Facet-Structure Decomposition", x=0.04, ha="left", fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    return _save_figure(fig, target_dir, "fig3_info_loss_bridge", records)


def _plot_fig4_single_facet_mismatch(bundles: dict, target_dir: Path):
    import matplotlib.pyplot as plt
    import numpy as np

    backends = [b for b in ("bert", "specter2") if "diagnostics" in bundles.get(b, {})]
    if not backends:
        return None
    facets = ["problem", "task", "method", "dataset", "contribution"]
    fig, axes = plt.subplots(1, len(backends), figsize=(6.5 * len(backends), 4.5), squeeze=False)
    x = np.arange(len(facets))
    records = []

    for idx, b in enumerate(backends):
        ax = axes[0, idx]
        sf = bundles[b]["diagnostics"]["single_facet"]
        hit3 = [sf[f]["metrics"]["hit@3"] * 100.0 for f in facets]
        cov = [sf[f]["test_coverage_pct"] for f in facets]
        w = [sf[f]["locked_exp_b_weight"] * 100.0 for f in facets]
        ax.bar(x, hit3, 0.45, color="#176B91", alpha=0.88, label="Single-Facet Hit@3 (%)")
        ax2 = ax.twinx()
        ax2.plot(x, w, "s--", color="#B81F40", linewidth=2, label="Locked Exp B Weight (%)")
        ax2.plot(x, cov, "o:", color="#247854", linewidth=1.8, label="Test Coverage (%)")
        ax.set_xticks(x)
        ax.set_xticklabels([f.capitalize() for f in facets])
        ax.set_ylabel("Single-Facet Test Hit@3 (%)")
        ax2.set_ylabel("Weight / Coverage (%)")
        ax.set_title(f"{b.upper()}: Facet Strength vs Locked Weight", loc="left", fontweight="bold")
        ax.grid(axis="y", color="#D5DCE2", linewidth=0.6, alpha=0.8)
        h1, l1 = ax.get_legend_handles_labels()
        h2, l2 = ax2.get_legend_handles_labels()
        ax.legend(h1 + h2, l1 + l2, loc="upper right", fontsize=8, frameon=False)
        for f in facets:
            records.append({
                "backend": b, "facet": f,
                "hit@3_pct": sf[f]["metrics"]["hit@3"] * 100.0,
                "mrr": sf[f]["metrics"]["mrr"],
                "venue_cosine_margin": sf[f]["venue_cosine_margin"],
                "test_cov_pct": sf[f]["test_coverage_pct"],
                "locked_weight_pct": sf[f]["locked_exp_b_weight"] * 100.0,
            })

    fig.suptitle("Fig. 4: Single-Facet Discriminability vs Locked Exp B Weights", x=0.04, ha="left", fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    return _save_figure(fig, target_dir, "fig4_single_facet_mismatch", records)


def _plot_fig5_subsampling_curve(bundles: dict, target_dir: Path):
    import matplotlib.pyplot as plt
    import numpy as np

    backends = [b for b in ("bert", "specter2") if "diagnostics" in bundles.get(b, {})]
    if not backends:
        return None
    fig, axes = plt.subplots(1, len(backends), figsize=(6.5 * len(backends), 4.5), squeeze=False)
    styles = {
        "fulltext": ("Full-text", "#333333", "o-"),
        "facet_first": ("Facet-First (w*)", "#176B91", "s--"),
        "adaptive_fusion": ("Adaptive Fusion", "#247854", "^-"),
    }
    records = []
    for idx, b in enumerate(backends):
        ax = axes[0, idx]
        curve = bundles[b]["diagnostics"]["subsampling"]["curve"]
        xs = np.array([row["n_v"] for row in curve])
        for m_key, (label, color, fmt) in styles.items():
            mean = np.array([row[m_key]["hit@3_mean"] * 100.0 for row in curve])
            std = np.array([row[m_key]["hit@3_std"] * 100.0 for row in curve])
            ax.fill_between(xs, mean - std, mean + std, color=color, alpha=0.12)
            ax.plot(xs, mean, fmt, color=color, linewidth=2, label=label)
            for row in curve:
                records.append({
                    "backend": b, "n_v": row["n_v"], "method": m_key,
                    "hit@3_mean_pct": row[m_key]["hit@3_mean"] * 100.0,
                    "hit@3_std_pct": row[m_key]["hit@3_std"] * 100.0,
                    "mrr_mean": row[m_key]["mrr_mean"],
                })
        ax.set_xticks(xs)
        ax.set_xlabel("Train Papers per Head Venue ($N_v$)")
        ax.set_ylabel("Head-Subset Test Hit@3 (%)")
        ax.set_title(f"{b.upper()}: Density Curve (5 seeds)", loc="left", fontweight="bold")
        ax.grid(axis="y", color="#D5DCE2", linewidth=0.6, alpha=0.8)
        ax.legend(frameon=False)
    fig.suptitle("Fig. 5: Impact of Historical Venue Density on 5-Facet Performance", x=0.04, ha="left", fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    return _save_figure(fig, target_dir, "fig5_subsampling_curve", records)


def _plot_fig6_cross_llm_correlation(bundles: dict, target_dir: Path):
    import matplotlib.pyplot as plt
    import numpy as np

    backends = [b for b in ("bert", "specter2") if "exp_d" in bundles.get(b, {})]
    if not backends:
        return None
    fig, axes = plt.subplots(1, len(backends), figsize=(6.5 * len(backends), 4.5), squeeze=False)
    records = []
    for idx, b in enumerate(backends):
        ax = axes[0, idx]
        ed1 = bundles[b]["exp_d"]["exp_d1"]
        by_mode = ed1.get("cross_llm_by_mode", {})
        for mode_key, label, color, marker in [
            ("paper_first_sum_knn", "Paper-First (Sum-kNN)", "#9B4B0F", "s"),
            ("facet_first_winner", "Facet-First (Top-m)", "#176B91", "o"),
        ]:
            rows = by_mode.get(mode_key, [])
            if not rows:
                continue
            xs = np.array([r["exp_a"]["micro_f1"] for r in rows], dtype=float)
            ys = np.array([r["metrics"]["mrr"] for r in rows], dtype=float)
            ax.scatter(xs, ys, color=color, marker=marker, s=75, label=label, zorder=4)
            if len(xs) >= 2:
                m_slope, b_int = np.polyfit(xs, ys, 1)
                x_line = np.linspace(xs.min(), xs.max(), 50)
                ax.plot(x_line, m_slope * x_line + b_int, "--", color=color, alpha=0.6)
            for r in rows:
                ax.annotate(r["extractor"], (r["exp_a"]["micro_f1"], r["metrics"]["mrr"]),
                            xytext=(4, 4), textcoords="offset points", fontsize=8, color=color)
                records.append({
                    "backend": b, "mode": mode_key, "extractor": r["extractor"],
                    "exp_a_micro_f1": r["exp_a"]["micro_f1"], "conf_mrr": r["metrics"]["mrr"],
                    "conf_hit3": r["metrics"]["hit@3"],
                })
        ax.set_xlabel("Exp A Micro-F1 (%)")
        ax.set_ylabel("Conference Test MRR")
        ax.set_title(f"{b.upper()}: Exp A -> Conference Correlation", loc="left", fontweight="bold")
        ax.grid(True, color="#D5DCE2", linewidth=0.6, alpha=0.8)
        ax.legend(frameon=False)
    fig.suptitle("Fig. 6: Cross-LLM Extraction Quality vs Conference Ranking (5 Raw LLMs)", x=0.04, ha="left", fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    return _save_figure(fig, target_dir, "fig6_cross_llm_correlation", records)


def render_ieee_figures(results_dir: Path | str, target_dir: Optional[Path | str] = None) -> dict:
    """Render all available IEEE publication figures (Figs 1-6) from saved JSON results."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    results_path = Path(results_dir)
    out_path = Path(target_dir) if target_dir else (results_path / "figures")
    out_path.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 10,
        "axes.spines.top": False, "axes.spines.right": False,
        "svg.fonttype": "none", "savefig.facecolor": "white",
    })
    bundles = {b: _load_backend_bundle(results_path, b) for b in ("bert", "specter2")}
    outputs = {}
    for name, fn in (
        ("fig1_encoder_comparison", _plot_fig1_encoder_comparison),
        ("fig2_regime_decomposition", _plot_fig2_regime_decomposition),
        ("fig3_info_loss_bridge", _plot_fig3_info_loss_bridge),
        ("fig4_single_facet_mismatch", _plot_fig4_single_facet_mismatch),
        ("fig5_subsampling_curve", _plot_fig5_subsampling_curve),
        ("fig6_cross_llm_correlation", _plot_fig6_cross_llm_correlation),
    ):
        res = fn(bundles, out_path)
        if res is not None:
            outputs[name] = res
    return outputs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?", type=Path, help="Legacy sensitivity source JSON")
    parser.add_argument("output_dir", nargs="?", type=Path, help="Output directory")
    parser.add_argument("--ieee", action="store_true", help="Generate all 6 IEEE figures from results_dir")
    parser.add_argument("--results-dir", type=Path, default=Path("results/conference_recommendation_v2"))
    args = parser.parse_args()
    if args.ieee:
        generated = render_ieee_figures(args.results_dir, args.output_dir)
        print(f"Generated {len(generated)} IEEE figures in {args.output_dir or (args.results_dir / 'figures')}")
    else:
        if args.source is None or args.output_dir is None:
            parser.error("Provide <source> <output_dir> or pass --ieee")
        _plot(json.loads(args.source.read_text(encoding="utf-8")), args.output_dir)
