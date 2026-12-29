"""All figure styling lives here."""
import io
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

# Okabe-Ito: distinguishable with common colour-vision deficiencies.
COLORS = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#7F7F7F", "#000000"]
BASE = {"font.family": "DejaVu Sans", "svg.fonttype": "none", "pdf.fonttype": 42,
        "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
        "axes.prop_cycle": plt.cycler(color=COLORS), "figure.dpi": 110,
        "figure.constrained_layout.use": True}
THEMES = {
    "journal": {**BASE, "font.size": 9, "axes.linewidth": 0.8, "lines.linewidth": 1.4},
    "prism": {**BASE, "font.size": 11, "font.weight": "bold", "axes.labelweight": "bold",
              "axes.titleweight": "bold", "axes.linewidth": 1.8, "xtick.major.width": 1.8,
              "ytick.major.width": 1.8, "xtick.major.size": 6, "ytick.major.size": 6,
              "lines.linewidth": 2},
}


def use(name):
    plt.close("all")
    plt.rcdefaults()
    plt.rcParams.update(THEMES[name])


def new(w=4.2, h=3.4, **kw):
    return plt.subplots(figsize=(w, h), **kw)


def group_plot(data, ylabel, xlabel="", kind="mean"):
    """Every point plus mean with SD, or a box plot for rank tests."""
    fig, ax = new(max(3.2, 1.1 * len(data) + 1.2))
    rng = np.random.default_rng(0)
    for i, (k, v) in enumerate(data.items()):
        c = COLORS[i % len(COLORS)]
        if kind == "mean":
            ax.bar(i, np.mean(v), width=0.6, color=c, alpha=0.3, edgecolor=c)
            ax.errorbar(i, np.mean(v), yerr=np.std(v, ddof=1), color="black", capsize=5)
        else:
            ax.boxplot(v, positions=[i], widths=0.55, showfliers=False, medianprops={"color": "black"})
        ax.scatter(i + rng.uniform(-0.14, 0.14, len(v)), v, s=14, color=c, zorder=3, linewidths=0)
    ax.set_xticks(range(len(data)), list(data))
    ax.set_xlim(-0.6, len(data) - 0.4)
    ax.set_ylabel(ylabel + (" (mean, SD)" if kind == "mean" else ""))
    ax.set_xlabel(xlabel)
    return fig


def heat(m, rows, cols, label, fmt="{:.2f}", cmap="Blues", lo=None, hi=None, xlabel="", ylabel=""):
    """A table drawn as colours, with the value written in every cell."""
    m = np.asarray(m, float)
    fig, ax = new(max(3.6, 0.62 * m.shape[1] + 2), max(2.8, 0.42 * m.shape[0] + 1.4))
    im = ax.imshow(m, cmap=cmap, vmin=lo, vmax=hi, aspect="auto")
    for i, j in np.ndindex(*m.shape):
        r, g, b, _ = im.cmap(im.norm(m[i, j]))
        ax.text(j, i, fmt.format(m[i, j]), ha="center", va="center", fontsize=7, color="white" if 0.3 * r + 0.59 * g + 0.11 * b < 0.55 else "black")
    ax.set_xticks(range(len(cols)), cols, rotation=45 if max(map(len, cols)) > 6 else 0, ha="right" if max(map(len, cols)) > 6 else "center")
    ax.set_yticks(range(len(rows)), rows)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    fig.colorbar(im, ax=ax, label=label, shrink=0.9)
    return fig


def export(fig, fmt, dpi=300):
    buf = io.BytesIO()
    kw = {"pil_kwargs": {"compression": "tiff_lzw"}} if fmt == "tiff" else {}
    fig.savefig(buf, format=fmt, dpi=dpi, facecolor="white", **kw)
    return buf.getvalue()
