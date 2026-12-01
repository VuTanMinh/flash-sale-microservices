"""Result charts for the Deployment and Evaluation chapter, drawn from the committed official data.

Reads report/figures/official/runs.csv (one row per official run, written by analyze_official.py) and draws four
charts into report/figures/official/: throughput, stock-decision and completion latency, CPU by component, and
refusals under overload. Every value comes from runs.csv; the median of the three runs of a cell is the line or bar,
and each run is a dot where that helps. It also writes the headline table (tab-headline.tex, medians from cells.csv)
and the backlog recovery chart (fig-recovery-rates), which reads the samples of every overload run from the official
evidence bundles with the definitions of analyze_official.py. The style (colours, markers, fonts) follows the charts
of analyze_official.py, which this script does not change.
Usage: python results_charts.py [evidence-folder]   (default: tests/evidence/20261105T104832Z-official)
"""
import csv
import math
import os
import statistics
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

here = os.path.dirname(os.path.abspath(__file__))
out = os.path.join(here, "official")
plt.rcParams.update({"font.size": 11, "axes.titlesize": 12, "axes.labelsize": 11,
                     "xtick.labelsize": 10.5, "ytick.labelsize": 10.5, "legend.fontsize": 10.5,
                     "font.family": "DejaVu Sans", "svg.fonttype": "none", "pdf.fonttype": 42})
SERIES = [("C1", 1, "C1", "#2a78d6", "o"), ("C2", 1, "C2", "#eb6834", "s"), ("C3", 1, "C3", "#1baf7a", "^"),
          ("C4", 1, "C4, 1 cons.", "#eda100", "D"), ("C4", 2, "C4, 2 cons.", "#e87ba4", "v"),
          ("C4", 4, "C4, 4 cons.", "#008300", "P")]
GRID = "#e6e5e0"
RATES = [50, 100, 200, 400]


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


cells = defaultdict(list)
for r in csv.DictReader(open(os.path.join(out, "runs.csv"), encoding="utf-8")):
    rr = {k: num(v) for k, v in r.items()}
    cells[(r["config"], int(float(r["replicas"])), int(float(r["rate"])))].append(rr)


def vals(cfg, n, rate, f, scale=1.0):
    return [r[f] / scale for r in cells.get((cfg, n, rate), []) if r.get(f) is not None]


def med(cfg, n, rate, f, scale=1.0):
    v = vals(cfg, n, rate, f, scale)
    return statistics.median(v) if v else None


def style(ax):
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def save(fig, name):
    fig.savefig(os.path.join(out, name + ".png"), dpi=200, bbox_inches="tight")
    fig.savefig(os.path.join(out, name + ".pdf"), bbox_inches="tight", metadata={"CreationDate": None, "Producer": None, "Creator": None})
    plt.close(fig)


def lines_per_rate(ax, f, series, scale=1.0, log=False):
    for i, (cfg, n, lab, col, mk) in enumerate(SERIES):
        if (cfg, n) not in series:
            continue
        xs, ms = [], []
        for rate in RATES:
            v = vals(cfg, n, rate, f, scale)
            if not v:
                continue
            x = math.log2(rate) + (i - 2.5) * 0.04
            for y in v:
                ax.scatter(x, y, s=14, color=col, marker=mk, alpha=0.5, linewidths=0, zorder=3)
            xs.append(x); ms.append(statistics.median(v))
        if xs:
            ax.plot(xs, ms, color=col, linewidth=2, marker=mk, markersize=6.5, label=lab, zorder=4,
                    markeredgecolor="white", markeredgewidth=1)
    if log:
        ax.set_yscale("log")
    ax.set_xticks([math.log2(r) for r in RATES], [str(r) for r in RATES])
    ax.set_xlabel("Requested rate (req/s)")
    style(ax)


ALL = {(c, n) for c, n, *_ in SERIES}
ED = {(c, n) for c, n, *_ in SERIES if c != "C1"}

# 1. throughput: accepted orders per second and orders completed per second during the load
fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.7), sharey=True)
lines_per_rate(axes[0], "accepted_per_s", ALL)
axes[0].set_title("Accepted orders")
axes[0].set_ylabel("orders/s")
lines_per_rate(axes[1], "done_load_per_s", ED)
axes[1].set_title("Completed during the load")
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=6, frameon=False, bbox_to_anchor=(0.5, -0.08), fontsize=10)
fig.tight_layout(rect=(0, 0.06, 1, 1))
save(fig, "fig-throughput")

# 2. stock-decision and completion latency p95 of the event-driven designs (seconds, log scale)
fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.7), sharey=True)
lines_per_rate(axes[0], "dec_p95", ED, scale=1000.0, log=True)
axes[0].set_title("Stock decision p95")
axes[0].set_ylabel("s (log scale)")
lines_per_rate(axes[1], "comp_p95", ED, scale=1000.0, log=True)
axes[1].set_title("Completion p95")
# labelled ticks at 1-2-5 steps inside the existing log range, so values below 10 s can be read
from matplotlib.ticker import NullFormatter
lo, hi = axes[0].get_ylim()
ticks = [t for t in (0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500) if lo <= t <= hi]
axes[0].set_yticks(ticks)
axes[0].set_yticklabels([f"{t:g}" for t in ticks])
axes[0].yaxis.set_minor_formatter(NullFormatter())
axes[0].set_ylim(lo, hi)
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=5, frameon=False, bbox_to_anchor=(0.5, -0.08), fontsize=10)
fig.tight_layout(rect=(0, 0.06, 1, 1))
save(fig, "fig-decision-completion")

# 3. CPU by component during the load (% of the host), median of the three runs, one panel per rate
parts = [("cpu_order", "Order Service", "#2a78d6"), ("cpu_inventory", "Inventory Service", "#1baf7a"),
         ("cpu_worker", "Process Worker", "#eda100"), ("cpu_infra", "Infrastructure", "#9e9c94")]
fig, axes = plt.subplots(1, 4, figsize=(7.6, 3.6), sharey=True)
for ax, rate in zip(axes, RATES):
    names = []
    for j, (cfg, n, lab, *_r) in enumerate(SERIES):
        bottom = 0.0
        for f, pl, col in parts:
            v = med(cfg, n, rate, f)
            if v is None:
                continue
            ax.bar(j, max(v, 0.0), bottom=bottom, color=col, width=0.72, label=pl if (rate == 50 and j == 0) or (rate == 50 and f == "cpu_worker" and j == 1) else None)
            bottom += max(v, 0.0)
        names.append(lab.replace(", ", "\n").replace(" cons.", ""))
    ax.set_xticks(range(len(names)), names, fontsize=10)
    ax.set_title(f"{rate}/s")
    style(ax)
axes[0].set_ylabel("% of the host")
handles = [plt.Rectangle((0, 0), 1, 1, color=c) for _, _, c in parts]
fig.legend(handles, [p for _, p, _ in parts], loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, -0.07), fontsize=10)
fig.tight_layout(rect=(0, 0.07, 1, 1))
save(fig, "fig-cpu")

# 4. refusals under overload: share of submissions refused by the gateway (429) and by admission (503)
fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.5), sharey=True)
for ax, rate in zip(axes, (200, 400)):
    names = []
    for j, (cfg, n, lab, *_r) in enumerate(SERIES):
        rs = cells.get((cfg, n, rate), [])
        s429 = [100.0 * r["n429"] / r["submissions"] for r in rs if r.get("submissions")]
        s503 = [100.0 * r["n503"] / r["submissions"] for r in rs if r.get("submissions")]
        a = statistics.median(s429) if s429 else 0.0
        b = statistics.median(s503) if s503 else 0.0
        ax.bar(j, a, color="#c62828", width=0.72)
        ax.bar(j, b, bottom=a, color="#f9a825", width=0.72)
        names.append(lab.replace(", ", "\n").replace(" cons.", ""))
    ax.set_xticks(range(len(names)), names, fontsize=10.5)
    ax.set_title(f"{rate}/s")
    style(ax)
axes[0].set_ylabel("% of submissions")
handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in ("#c62828", "#f9a825")]
fig.legend(handles, ["429 from the gateway", "503 from admission"], loc="lower center", ncol=2, frameon=False,
           bbox_to_anchor=(0.5, -0.07), fontsize=10)
fig.tight_layout(rect=(0, 0.07, 1, 1))
save(fig, "fig-refusals")

print("charts written to", out)


# 6. headline table: one row per cell, the median of the three runs (values read from cells.csv)
cellrows = {}
for r in csv.DictReader(open(os.path.join(out, "cells.csv"), encoding="utf-8")):
    cellrows[(r["config"], int(float(r["replicas"])), int(float(r["rate"])))] = {k: num(v) for k, v in r.items()}


def fmt(v, dec=0, scale=1.0):
    if v is None:
        return "n/a"
    v = v / scale
    return f"{v:,.{dec}f}"


lines = [r"\begin{tabular}{llrrrrrr}", r"\toprule",
         r"\rowcolor{gray!15} \textbf{CONFIG.} & \textbf{RATE} & \textbf{ACHIEVED} & \textbf{API P95 (ms)} & "
         r"\textbf{COMPLETION P95 (s)} & \textbf{DONE/s IN LOAD} & \textbf{REFUSED \%} & \textbf{DRAIN (s)} \\",
         r"\midrule"]
prev = None
for cfg, n, lab, *_r in SERIES:
    for rate in RATES:
        c = cellrows.get((cfg, n, rate))
        if not c:
            continue
        if prev is not None and prev != (cfg, n):
            lines.append(r"\addlinespace[2pt]")
        prev = (cfg, n)
        comp = fmt(c.get("comp_p95_median"), 1, 1000.0) if cfg != "C1" else "n/a"
        lines.append(f"{lab} & {rate} & {fmt(c.get('achieved_median'), 1)} & {fmt(c.get('api_p95_median'))} & {comp} & "
                     f"{fmt(c.get('done_load_per_s_median'), 1)} & {fmt(c.get('overload_pct_median'), 1)} & "
                     f"{fmt(c.get('drain_s_median'))} " + "\\\\")
lines += [r"\bottomrule", r"\end{tabular}"]
open(os.path.join(out, "tab-headline.tex"), "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
print("headline table written")

# 6b. the same headline values at 200 requests/s offered only, for the report (the other rates are in the figures
# and, per cell with ranges, in the supplement)
HEAD_RATE = 200
lines = [r"\begin{tabular}{lrrrrrr}", r"\toprule",
         r"\rowcolor{gray!15} \textbf{CONFIG.} & \textbf{ACHIEVED} & \textbf{\stk{API P95}{(ms)}} & "
         r"\textbf{\stk{COMPLETION}{P95 (s)}} & \textbf{\stk{DONE/s}{IN LOAD}} & \textbf{\stk{REFUSED}{\%}} & "
         r"\textbf{\stk{DRAIN}{(s)}} \\",
         r"\midrule"]
for cfg, n, lab, *_r in SERIES:
    c = cellrows.get((cfg, n, HEAD_RATE))
    if not c:
        continue
    comp = fmt(c.get("comp_p95_median"), 1, 1000.0) if cfg != "C1" else "n/a"
    lines.append(f"{lab} & {fmt(c.get('achieved_median'), 1)} & {fmt(c.get('api_p95_median'))} & {comp} & "
                 f"{fmt(c.get('done_load_per_s_median'), 1)} & {fmt(c.get('overload_pct_median'), 1)} & "
                 f"{fmt(c.get('drain_s_median'))} " + "\\\\")
lines += [r"\bottomrule", r"\end{tabular}"]
open(os.path.join(out, "tab-headline-200.tex"), "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
print("headline table at 200/s written")


# 7. backlog recovery after the overload cells (200 and 400/s, event-driven designs): one row per rate, one panel per
# backlog measure, one line per run in the colour of its design; dashed = the run waited for the 300 s reconciliation.
# The samples are read from the official evidence bundles with the definitions of analyze_official.py: unfinished
# orders = accepted - (completed + rejected), each counted from the run's first sample; Outbox = unpublished rows
# summed over services; queues = ready + unacknowledged messages in the main queues (no DLQ, no retry queue).
# Usage: python results_charts.py [evidence-folder]   (default: tests/evidence/20261105T104832Z-official)
import atexit, json, re, shutil, sys, tarfile, tempfile
from datetime import datetime
from matplotlib.lines import Line2D

repo = os.path.dirname(os.path.dirname(here))
ev = sys.argv[1] if len(sys.argv) > 1 else os.path.join(repo, "tests", "evidence", "20261105T104832Z-official")
tmp = tempfile.mkdtemp(prefix="recovery-")
atexit.register(shutil.rmtree, tmp, True)
for name in os.listdir(ev):
    if name.startswith("w14-rep") and name.endswith(".tgz") and not name.endswith("-jtl.tgz"):
        sub = os.path.join(tmp, name.split("-")[1], "backend")
        os.makedirs(sub, exist_ok=True)
        with tarfile.open(os.path.join(ev, name)) as t:
            t.extractall(sub, filter="data")
with tarfile.open(os.path.join(ev, "manifests.tgz")) as t:
    t.extractall(os.path.join(tmp, "manifests"), filter="data")


def epoch(t):
    return datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp()


def recovery(rep, rid):
    m = json.load(open(os.path.join(tmp, "manifests", rep, rid, "manifest.json"), encoding="utf-8-sig"))
    end = m["load"]["last_ms"] / 1000.0
    ob, acc, done, mq = defaultdict(float), {}, {}, {}
    inv_ob = {}  # each Inventory replica reports the whole shared Outbox table: keep the largest, do not add
    with open(os.path.join(tmp, rep, "backend", rid, "samples.csv"), encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            v = num(row["value"])
            if v is None:
                continue
            t = row["utc_time"]
            if row["name"] == "flashsale_outbox_unpublished":
                if "service=inventory-service" in row["labels"]:
                    inv_ob[t] = max(inv_ob.get(t, 0.0), v)
                else:
                    ob[t] += v
            elif row["name"] in ("messages_ready", "messages_unacknowledged") and row["labels"].startswith("queue="):
                q = row["labels"][6:]
                if not q.endswith(".dlq") and ".retry." not in q:
                    mq[t] = mq.get(t, 0) + v
            elif row["name"] == "flashsale_orders_accepted_total":
                acc[t] = acc.get(t, 0) + v
            elif row["name"] == "flashsale_orders_outcome_total" and re.search(r'outcome="?(Completed|Rejected)"?(;|$)', row["labels"]):
                done[t] = done.get(t, 0) + v
    for t, v in inv_ob.items():
        ob[t] += v
    ts = sorted(set(acc) & set(done))
    rec = []
    if ts:
        a0, d0 = acc[ts[0]], done[ts[0]]
        for t in sorted(set(ts) | set(ob) | set(mq)):
            unf = (acc[t] - a0) - (done[t] - d0) if t in acc and t in done else None
            rec.append((epoch(t) - end, unf, ob.get(t), mq.get(t)))
    return rec


runrows = list(csv.DictReader(open(os.path.join(out, "runs.csv"), encoding="utf-8")))
fig, axes = plt.subplots(2, 3, figsize=(7.4, 5.6), sharex=True, sharey="col")
measures = [(1, "Unfinished orders"), (2, "Unpublished Outbox rows"), (3, "Messages in main queues")]
for rowi, rate in enumerate((200, 400)):
    for cfg, n, lab, colr, mk in SERIES:
        if cfg == "C1":
            continue
        for r in runrows:
            if r["config"] != cfg or int(float(r["replicas"])) != n or int(float(r["rate"])) != rate:
                continue
            waited = (num(r["dead_lettered"]) or 0) > 0 and (num(r["drain_s"]) or 0) > 200
            pts = [p for p in recovery("rep" + str(int(float(r["rep"]))), r["run_id"]) if -5 <= p[0] <= 360]
            for coli, (idx, _) in enumerate(measures):
                xs = [p[0] for p in pts if p[idx] is not None]
                ys = [p[idx] for p in pts if p[idx] is not None]
                # sparse series markers, so the two greens (C3 and C4 with 4 consumers) can be told apart
                axes[rowi][coli].plot(xs, ys, color=colr, linewidth=1.1, alpha=0.9, linestyle="--" if waited else "-",
                                      marker=mk, markersize=3.6, markevery=(coli % 3, 7), markerfacecolor=colr,
                                      markeredgewidth=0)
    for coli in range(3):
        ax = axes[rowi][coli]
        style(ax)
        ax.axvline(300, color="#c3c2b7", linewidth=0.8, linestyle=":")
    axes[rowi][0].set_ylabel(f"{rate}/s offered")
for coli, (_, title) in enumerate(measures):
    axes[0][coli].set_title(title, fontsize=11)
    axes[1][coli].set_xlabel("s after the load")
handles = [Line2D([0], [0], color=c, linewidth=1.8, marker=mk, markersize=5, markeredgewidth=0, label=lab)
           for cfg, n, lab, c, mk in SERIES if cfg != "C1"] + \
          [Line2D([0], [0], color="#5c5b56", linewidth=1.4, linestyle="--", label="waited for reconciliation"),
           Line2D([0], [0], color="#c3c2b7", linewidth=1, linestyle=":", label="300 s after the load")]
fig.legend(handles=handles, loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, -0.01), fontsize=10)
fig.tight_layout(rect=(0, 0.1, 1, 1))
save(fig, "fig-recovery-rates")
print("recovery chart written")


# 7. results summary for the Conclusion: the headline values at 200 requests/s offered (cells.csv medians)
SUM_RATE = 200
sum_panels = [("accepted_per_s_median", "Accepted per second", 1.0, "{:.0f}"),
              ("done_load_per_s_median", "Completed per second during the load", 1.0, "{:.0f}"),
              ("api_p95_median", "API p95 (s)", 0.001, "{:.2f}"),
              ("overload_pct_median", "Requests refused (%)", 1.0, "{:.0f}")]
fig, axes = plt.subplots(2, 2, figsize=(7.4, 4.3))
for ax, (field, title, scale, form) in zip(axes.flat, sum_panels):
    labs, vs, cs = [], [], []
    for cfg, n, lab, colr, mk in SERIES:
        row = cellrows.get((cfg, n, SUM_RATE))
        if row is None:
            continue
        labs.append(lab.replace(", ", "\n").replace(" cons.", ""))
        vs.append((row.get(field) or 0) * scale)
        cs.append(colr)
    bars = ax.bar(range(len(vs)), vs, color=cs, width=0.68)
    for b, v in zip(bars, vs):
        ax.text(b.get_x() + b.get_width() / 2, b.get_height(), form.format(v), ha="center", va="bottom", fontsize=9.5)
    ax.set_title(title)
    ax.set_xticks(range(len(labs)))
    ax.set_xticklabels(labs, fontsize=9.5)
    ax.set_ylim(0, max(vs) * 1.2 if vs and max(vs) else 1)
    style(ax)
fig.tight_layout()
save(fig, "fig-summary")
print("summary chart written")
