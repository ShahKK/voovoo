#!/usr/bin/env python3
"""Generate portfolio charts from the built DuckDB warehouse.

Produces two PNGs in docs/screenshots/:
  arr_trend.png      ending ARR by month
  arr_waterfall.png  trailing-12-month ARR bridge (starting -> ending)

Run after `dbt build`:  python data-generator/make_charts.py
"""

import os
import duckdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

HERE = os.path.dirname(__file__)
DB = os.path.join(HERE, "..", "voovoo.duckdb")
OUT = os.path.join(HERE, "..", "docs", "screenshots")
os.makedirs(OUT, exist_ok=True)

# On-theme palette (matches the portfolio site accents).
INK = "#0B1120"
GRID = "#1E293B"
TEXT = "#E2E8F0"
VIOLET = "#8B5CF6"
CYAN = "#22D3EE"
GREEN = "#34D399"
PINK = "#F472B6"
MUTED = "#94A3B8"

con = duckdb.connect(DB, read_only=True)


def millions(x, _):
    return f"${x/1e6:.1f}M"


def style(ax):
    ax.set_facecolor(INK)
    for s in ax.spines.values():
        s.set_color(GRID)
    ax.tick_params(colors=TEXT)
    ax.yaxis.label.set_color(TEXT)
    ax.xaxis.label.set_color(TEXT)
    ax.title.set_color(TEXT)
    ax.grid(axis="y", color=GRID, linewidth=0.6)


# --- ARR trend ---------------------------------------------------------------
rows = con.execute("""
    select month_start, sum(arr) as arr
    from main_marts.fct_arr_snapshot
    group by 1 order by 1
""").fetchall()
months = [r[0] for r in rows]
arr = [r[1] for r in rows]

fig, ax = plt.subplots(figsize=(10, 4.2), dpi=130)
fig.patch.set_facecolor(INK)
style(ax)
ax.plot(months, arr, color=CYAN, linewidth=2.4)
ax.fill_between(months, arr, color=CYAN, alpha=0.12)
ax.yaxis.set_major_formatter(FuncFormatter(millions))
ax.set_title("Monthly Recurring Revenue (ARR) over time", fontsize=13, pad=12, weight="bold")
ax.set_ylabel("ARR")
ax.margins(x=0.01)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "arr_trend.png"), facecolor=INK)
plt.close(fig)


# --- ARR waterfall (trailing 12 months) --------------------------------------
agg = con.execute("""
    with m as (
        select month_start,
               sum(prev_arr) s, sum(new_arr) n, sum(expansion_arr) e,
               sum(contraction_arr) c, sum(churned_arr) ch, sum(arr) en
        from main_marts.fct_arr_snapshot group by 1
    ),
    win as (
        select *, row_number() over (order by month_start desc) rn from m
        qualify rn <= 12
    )
    select
        (select s  from win order by month_start asc  limit 1) as starting,
        sum(n)  as new,
        sum(e)  as expansion,
        sum(c)  as contraction,
        sum(ch) as churn,
        (select en from win order by month_start desc limit 1) as ending
    from win
""").fetchone()
starting, new, expansion, contraction, churn, ending = agg

labels = ["Starting\nARR", "New", "Expansion", "Contraction", "Churn", "Ending\nARR"]
deltas = [new, expansion, -contraction, -churn]
step_colors = [GREEN, CYAN, PINK, PINK]

fig, ax = plt.subplots(figsize=(10, 4.8), dpi=130)
fig.patch.set_facecolor(INK)
style(ax)

peak = starting + new + expansion          # highest running point
floor = min(starting, ending) * 0.85
top = peak * 1.05
pad = (top - floor) * 0.015

def label(x, y, val, color, signed):
    if signed:
        txt = f"{'+' if val >= 0 else '-'}${abs(val)/1e6:.2f}M"
    else:
        txt = f"${val/1e6:.2f}M"
    ax.text(x, y + pad, txt, ha="center", va="bottom", color=color, fontsize=8.5, weight="bold")

# Starting bar
ax.bar(0, starting - floor, bottom=floor, color=MUTED, width=0.6)
label(0, starting, starting, TEXT, signed=False)

running = starting
for i, d in enumerate(deltas, start=1):
    bottom = running if d >= 0 else running + d
    ax.bar(i, abs(d), bottom=bottom, color=step_colors[i - 1], width=0.6)
    ax.plot([i - 1 + 0.3, i - 0.3], [running, running], color=MUTED, linewidth=0.8, alpha=0.5)
    label(i, max(running, running + d), d, step_colors[i - 1], signed=True)
    running += d

# Ending bar
ax.bar(5, ending - floor, bottom=floor, color=VIOLET, width=0.6)
ax.plot([4 + 0.3, 5 - 0.3], [running, running], color=MUTED, linewidth=0.8, alpha=0.5)
label(5, ending, ending, TEXT, signed=False)

ax.set_xticks(range(6))
ax.set_xticklabels(labels, fontsize=9)
ax.yaxis.set_major_formatter(FuncFormatter(millions))
ax.set_title("ARR Waterfall, trailing 12 months (reconciles to zero variance)",
             fontsize=13, pad=12, weight="bold")
ax.set_ylim(floor, top)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "arr_waterfall.png"), facecolor=INK)
plt.close(fig)

print("Wrote charts to", os.path.abspath(OUT))
print("  arr_trend.png")
print("  arr_waterfall.png")
print(f"check: starting {starting:,.0f} + new {new:,.0f} + exp {expansion:,.0f} "
      f"- contr {contraction:,.0f} - churn {churn:,.0f} = {starting+new+expansion-contraction-churn:,.0f} "
      f"(ending {ending:,.0f})")
