import os
import uuid
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

CHARTS_DIR = "charts"
os.makedirs(CHARTS_DIR, exist_ok=True)

COLOR = "#D9541E"   # ab chart bhi theme wale burnt orange mein!


def _shorten(s, max_len=14):
    s = str(s)
    return s if len(s) <= max_len else s[: max_len - 3] + "..."


def make_chart(df: pd.DataFrame, chart_type: str, title: str) -> str:
    """df ki PEHLI 2 columns: pehli = label/time, doosri = value"""
    labels = df.iloc[:, 0].map(_shorten)
    values = pd.to_numeric(df.iloc[:, 1], errors="coerce")

    fig, ax = plt.subplots(figsize=(8, 4.5))

    if chart_type == "pie":
        ax.pie(values, labels=labels, autopct="%1.1f%%", textprops={"fontsize": 9})
    elif chart_type == "line":
        ax.plot(labels, values, marker="o", color=COLOR, linewidth=2)
        ax.grid(alpha=0.3)
        plt.setp(ax.get_xticklabels(), rotation=30, ha="right", fontsize=9)
    else:  # bar
        ax.bar(labels, values, color=COLOR)
        ax.grid(axis="y", alpha=0.3)
        plt.setp(ax.get_xticklabels(), rotation=30, ha="right", fontsize=9)

    ax.set_title(title, fontsize=13, fontweight="bold")
    fig.tight_layout()

    fname = f"chart_{uuid.uuid4().hex[:8]}.png"
    fig.savefig(os.path.join(CHARTS_DIR, fname), dpi=150, bbox_inches="tight")
    plt.close(fig)
    return fname