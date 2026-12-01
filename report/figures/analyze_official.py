"""Week 14 official runs: per-run metrics, per-cell summaries, LaTeX tables and figures.

    python analyze_official.py [<evidence-dir>]
    python analyze_official.py --runs <dir-of-run-folders> [<out-dir>]   (a reproduction)

<evidence-dir> defaults to tests/evidence/20261105T104832Z-official. The script
unpacks the copied bundles into a temporary folder and reads, for every run:
  manifest.json + official.json  (local manifests.tgz)    rate, accepted, drain, validator exit
  raw.jtl                         (w14-repN-jtl.tgz)        client latency and response codes
  summary.json, stage-intervals.csv, samples.csv, validator.log  (w14-repN-backend.tgz)
Outputs go to report/figures/official/: runs.csv (one row per run), cells.csv
(median and range per cell), tab-*.tex (included by report.tex) and fig-*.png/pdf.

Definitions (fixed before the analysis, see docs/week14-freeze.md section 8):
  percentiles are nearest-rank (rank ceil(p n)); a cell is the median of its 3 runs
  with the range in brackets; API latency is over 2xx submissions only; Drain is
  run-matrix's drain_seconds (the extractor's drain_time_s does not apply to matrix
  runs: the collector stops when the drain check passes, so no drained sample exists);
  completed throughput = completed orders / (60 s load + drain).
"""
import atexit
import csv
import io
import json
import math
import os
import re
import shutil
import statistics
import sys
import tarfile
import tempfile
from datetime import datetime

from collections import defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

here = os.path.dirname(os.path.abspath(__file__))
repo = os.path.abspath(os.path.join(here, "..", ".."))
# --supplementary <evidence-dir>: the 18 supplementary runs of 6 November
# (docs/week14-supplementary-runs.md), same layout as the official evidence;
# outputs go to report/figures/supplementary/ and are never pooled with the official cells.
SUPP = len(sys.argv) > 2 and sys.argv[1] == "--supplementary"
# --backpressure <evidence-dir>: the post-freeze Process Worker A/B of 7 November
# (docs/week14-backpressure-fix.md), frozen against fixed Worker on one host pair;
# outputs go to report/figures/backpressure/
BP = len(sys.argv) > 2 and sys.argv[1] == "--backpressure"
if SUPP or BP:
    ev = sys.argv[2]
    out = os.path.join(here, "supplementary" if SUPP else "backpressure")
else:
    ev = sys.argv[1] if len(sys.argv) > 1 else os.path.join(repo, "tests", "evidence", "20261105T104832Z-official")
    out = os.path.join(here, "official")
os.makedirs(out, exist_ok=True)

# Figures are drawn about 7 to 7.6 in wide and placed at the text width (6.3 in), so these sizes print at
# about 9 to 10 pt in the report.
plt.rcParams.update({"font.size": 11, "axes.titlesize": 12, "axes.labelsize": 11,
                     "xtick.labelsize": 10.5, "ytick.labelsize": 10.5, "legend.fontsize": 10.5,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#8a8a85", "axes.labelcolor": "#2b2b29",
                     "xtick.color": "#5c5b56", "ytick.color": "#5c5b56", "text.color": "#2b2b29"})
# categorical slots in fixed order (validated: CVD and normal-vision separation pass);
# every series also has its own marker, and every figure has a table beside it.
SERIES = [("C1", 1, "C1", "#2a78d6", "o"), ("C2", 1, "C2", "#eb6834", "s"), ("C3", 1, "C3", "#1baf7a", "^"),
          ("C4", 1, "C4, 1 cons.", "#eda100", "D"), ("C4", 2, "C4, 2 cons.", "#e87ba4", "v"),
          ("C4", 4, "C4, 4 cons.", "#008300", "P")]
GRID = "#e6e5e0"
HOST_VCPUS = 2  # m7i-flex.large, the backend of every official run


def pct(vals, p):
    v = sorted(vals)
    if not v:
        return None
    return v[max(0, math.ceil(p / 100.0 * len(v)) - 1)]


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def to_epoch(t):
    return datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp()


# ------------------------------------------------------------------ plain run folders
# python analyze_official.py --runs <dir> [<out-dir>]
# <dir> holds run folders as run-matrix.ps1 writes them (manifest.json, raw.jtl,
# samples.csv, validator.log), for example a reproduction on a fresh machine.
# Writes runs.csv, tab-runs.tex and one fig-<run-id>.png/pdf per run (responses per
# second, then the Outbox and queue backlog), with the same definitions as above.
def plain_runs(src, dst):
    os.makedirs(dst, exist_ok=True)
    rows = []
    for rid in sorted(d for d in os.listdir(src) if os.path.isfile(os.path.join(src, d, "manifest.json"))):
        d = os.path.join(src, rid)
        m = json.load(open(os.path.join(d, "manifest.json"), encoding="utf-8-sig"))
        val = open(os.path.join(d, "validator.log"), encoding="utf-8-sig", errors="replace").read() if os.path.exists(os.path.join(d, "validator.log")) else ""
        ok, codes, per_sec_ok, per_sec_ref = [], defaultdict(int), defaultdict(int), defaultdict(int)
        with open(os.path.join(d, "raw.jtl"), encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                if "submit" not in row["label"]:
                    continue
                c = row["responseCode"]
                codes[c] += 1
                sec = (int(row["timeStamp"]) + int(row["elapsed"])) // 1000
                if re.fullmatch(r"2\d\d", c):
                    ok.append(float(row["elapsed"]))
                    per_sec_ok[sec] += 1
                else:
                    per_sec_ref[sec] += 1
        n = sum(codes.values())
        refused = codes.get("429", 0) + codes.get("503", 0)
        ob, q = defaultdict(float), defaultdict(float)
        inv_ob = {}  # each Inventory replica reports the whole shared Outbox table: keep the largest, do not add
        if os.path.exists(os.path.join(d, "samples.csv")):
            with open(os.path.join(d, "samples.csv"), encoding="utf-8-sig", newline="") as f:
                for row in csv.DictReader(f):
                    v = num(row["value"])
                    if v is None:
                        continue
                    if row["name"] == "flashsale_outbox_unpublished":
                        if "service=inventory-service" in row["labels"]:
                            inv_ob[row["utc_time"]] = max(inv_ob.get(row["utc_time"], 0.0), v)
                        else:
                            ob[row["utc_time"]] += v
                    elif row["name"] in ("messages_ready", "messages_unacknowledged") and row["labels"].startswith("queue="):
                        qn = row["labels"][6:]
                        if not qn.endswith(".dlq") and ".retry." not in qn:
                            q[row["utc_time"]] += v
        for t, v in inv_ob.items():
            ob[t] += v
        r = dict(run_id=rid, config=m["config"], replicas=m["replicas"], requested_per_s=m["requested_per_s"],
                 status=m["status"], achieved_per_s=m["load"]["achieved_per_s"], submissions=n, accepted=len(ok),
                 refused=refused, other=n - len(ok) - refused, api_p50=pct(ok, 50), api_p95=pct(ok, 95), api_p99=pct(ok, 99),
                 drain_s=m["post"]["drain_seconds"], validator_exit=m["post"]["validator_exit"],
                 all_checks_hold="RESULT: all checks hold" in val, outbox_peak=max(ob.values()) if ob else None,
                 queues_peak=max(q.values()) if q else None, commit=m["prepare"].get("commit"))
        rows.append(r)
        # one figure per run: responses per second, then the backlog
        start = min(list(per_sec_ok) + list(per_sec_ref))
        fig, axes = plt.subplots(2, 1, figsize=(7.5, 5), sharex=True)
        xs = sorted(set(per_sec_ok) | set(per_sec_ref))
        axes[0].plot([x - start for x in xs], [per_sec_ok.get(x, 0) for x in xs], color="#2a78d6", linewidth=1.6, label="Accepted (2xx)")
        axes[0].plot([x - start for x in xs], [per_sec_ref.get(x, 0) for x in xs], color="#eb6834", linewidth=1.6, label="Refused (429/503)")
        axes[0].set_ylabel("per second")
        axes[0].set_title(f"{rid}: responses per second")
        axes[0].legend(frameon=False, loc="upper right")
        for series_, col, lab in ((q, "#1baf7a", "Messages in main queues"), (ob, "#e87ba4", "Outbox unpublished")):
            ts = sorted(series_)
            axes[1].plot([to_epoch(t) - start for t in ts], [series_[t] for t in ts], color=col, linewidth=1.6, label=lab)
        axes[1].set_xlabel("seconds from the first submission")
        axes[1].set_ylabel("messages / rows")
        axes[1].legend(frameon=False, loc="upper right")
        for ax in axes:
            ax.grid(axis="y", color=GRID, linewidth=0.8)
            ax.set_axisbelow(True)
        fig.savefig(os.path.join(dst, f"fig-{rid}.png"), dpi=200, bbox_inches="tight")
        fig.savefig(os.path.join(dst, f"fig-{rid}.pdf"), bbox_inches="tight", metadata={"CreationDate": None})
        plt.close(fig)
    cols = list(rows[0].keys()) if rows else []
    with open(os.path.join(dst, "runs.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            w.writerow([r[c] for c in cols])
    lines = [r"\begin{tabular}{llrrrrrrl}", r"\toprule",
             r"\rowcolor{gray!15} \textbf{RUN} & \textbf{CONFIG.} & \textbf{ACHIEVED} & \textbf{ACCEPTED} & \textbf{REFUSED} & \textbf{P50} & \textbf{P95} & \textbf{DRAIN (s)} & \textbf{VALIDATOR} \\", r"\midrule"]
    for r in rows:
        f0 = lambda v: "n/a" if v is None else f"{v:,.0f}"
        lines.append(f"\\nolinkurl{{{r['run_id']}}} & {r['config']} & {r['achieved_per_s']} & {r['accepted']:,} & {r['refused']:,} & "
                     f"{f0(r['api_p50'])} & {f0(r['api_p95'])} & {r['drain_s']} & {'all hold' if r['all_checks_hold'] else 'FAILED'} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    open(os.path.join(dst, "tab-runs.tex"), "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
    for r in rows:
        print(f"{r['run_id']}: {r['status']} achieved {r['achieved_per_s']}/s accepted {r['accepted']} refused {r['refused']} "
              f"p95 {r['api_p95']} ms drain {r['drain_s']} s validator {'all checks hold' if r['all_checks_hold'] else 'FAILED'}")
    print(f"{len(rows)} run(s) -> {dst}")
    return rows


if len(sys.argv) > 1 and sys.argv[1] == "--runs":
    rows = plain_runs(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else os.path.join(sys.argv[2], "figures"))
    sys.exit(0 if rows and all(r["status"] == "PASS" and r["all_checks_hold"] for r in rows) else 1)

# ------------------------------------------------------------------ unpack
tmp = tempfile.mkdtemp(prefix="w14-analysis-")
# the unpacked bundles (about 150 MB) are removed on every exit, normal, sys.exit or error
atexit.register(shutil.rmtree, tmp, True)
for name in os.listdir(ev):
    if name.startswith("w14-rep") and name.endswith(".tgz"):
        sub = os.path.join(tmp, name.split("-")[1], "jtl" if name.endswith("-jtl.tgz") else "backend")
        os.makedirs(sub, exist_ok=True)
        with tarfile.open(os.path.join(ev, name)) as t:
            t.extractall(sub, filter="data")
with tarfile.open(os.path.join(ev, "manifests.tgz")) as t:
    t.extractall(os.path.join(tmp, "manifests"), filter="data")

# ------------------------------------------------------------------ per run
runs = []
for rep in ("rep1", "rep2", "rep3"):
    mdir = os.path.join(tmp, "manifests", rep)
    for rid in sorted(d for d in os.listdir(mdir) if os.path.isdir(os.path.join(mdir, d))):
        m = json.load(open(os.path.join(mdir, rid, "manifest.json"), encoding="utf-8-sig"))
        o = json.load(open(os.path.join(mdir, rid, "official.json"), encoding="utf-8-sig"))
        b = os.path.join(tmp, rep, "backend", rid)
        s = json.load(open(os.path.join(b, "summary.json"), encoding="utf-8-sig"))
        val = open(os.path.join(b, "validator.log"), encoding="utf-8-sig", errors="replace").read()
        r = dict(rep=o["official_repeat"], run_id=rid, config=m["config"], replicas=int(m["replicas"]),
                 rate=int(m["requested_per_s"]), status=m["status"], validator_exit=m["post"]["validator_exit"],
                 achieved=m["load"]["achieved_per_s"], submissions=m["load"]["submissions"],
                 drain_s=m["post"]["drain_seconds"], duration_s=m["duration_s"])
        # client side, from the raw JTL (submissions only; there are no polls in open mode)
        codes = defaultdict(int)
        ok = []
        with open(os.path.join(tmp, rep, "jtl", rid, "raw.jtl"), encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                if "submit" not in row["label"]:
                    continue
                c = row["responseCode"]
                codes[c] += 1
                if re.fullmatch(r"2\d\d", c):
                    ok.append(float(row["elapsed"]))
        n = sum(codes.values())
        n429 = codes.get("429", 0)
        n503 = codes.get("503", 0)
        n2xx = len(ok)
        r.update(jtl_submissions=n, jtl_2xx=n2xx, n429=n429, n503=n503, other=n - n2xx - n429 - n503,
                 api_p50=pct(ok, 50), api_p95=pct(ok, 95), api_p99=pct(ok, 99), api_max=max(ok) if ok else None,
                 overload_pct=100.0 * (n429 + n503) / n if n else None,
                 error_pct=100.0 * (n - n2xx - n429 - n503) / n if n else None)
        # correctness, from the validator log of this run
        checks = {}
        for line in val.splitlines():
            mm = re.match(r"^\S+\s+(0b|\d)\.\s.*?\s(PASS|FAIL|INCONCLUSIVE|NOT APPLICABLE|SETUP ERROR)\s", line + " ")
            if mm:
                checks[mm.group(1)] = mm.group(2)
        r["checks"] = checks
        r["all_hold"] = "RESULT: all checks hold" in val
        mm = re.search(r"2\. successful_reservations <= initial\s+PASS\s+(?:Redis reservations (\d+).*?successful orders (\d+)|(\d+) <= )", val)
        sold = None
        if mm:
            sold = int(mm.group(2) or mm.group(3))
        r["sold"] = sold
        mm = re.search(r"1\. available_inventory >= 0\s+PASS\s+stock (-?\d+)", val)
        r["final_stock"] = int(mm.group(1)) if mm else None
        r["stock"] = int(m.get("stock") or 100000)
        db = s.get("database") if isinstance(s.get("database"), dict) else {}
        col = s.get("collector", {})
        if r["config"] == "C1":
            r.update(accepted=n2xx, completed=None, reserved_pct=100.0 * (sold or 0) / n2xx if n2xx else None,
                     stock_rej_pct=100.0 * (n2xx - (sold or 0)) / n2xx if n2xx else None,
                     dec_p50=r["api_p50"], dec_p95=r["api_p95"], dec_p99=r["api_p99"])
        else:
            sr = db.get("stock_rates_pct", {})
            r.update(accepted=db.get("accepted_count"), completed=db.get("completed_count"), pending=db.get("pending_count"),
                     reserved_pct=sr.get("reserved"), stock_rej_pct=sr.get("rejected"))
            # The extractor counts the orders accepted inside the load window (first to
            # last submission), which misses orders accepted just after the last send.
            # Accepted is the 2xx submissions instead, equal to run-matrix's database
            # count (db_accepted) in every run. When every check holds, every order is
            # terminal, so the orders outside the window add to Completed one for one
            # (the window's own Completed already excludes rejections).
            r["accepted_window"] = r["accepted"]
            if r["accepted"] is not None:
                if r["all_hold"] and r.get("completed") is not None:
                    outside = n2xx - r["accepted"]
                    rej_outside = 0
                    if m.get("stock") and int(m["stock"]) < n2xx:
                        rej_outside = None  # sell-out: rejections outside the window are not known here
                    r["completed"] = r["completed"] + outside if rej_outside == 0 else r["completed"]
                r["accepted"] = n2xx
            assert n2xx == int(m["post"]["db_accepted"]), (rid, n2xx, m["post"]["db_accepted"])
            dec, comp = [], []
            with open(os.path.join(b, "stage-intervals.csv"), encoding="utf-8-sig", newline="") as f:
                for row in csv.DictReader(f):
                    a, p = num(row["accepted_to_published_ms"]), num(row["published_to_decided_ms"])
                    if a is not None and p is not None:
                        dec.append(a + p)
                    c = num(row["accepted_to_completed_ms"])
                    if c is not None:
                        comp.append(c)
            r.update(dec_p50=pct(dec, 50), dec_p95=pct(dec, 95), dec_p99=pct(dec, 99),
                     comp_p50=pct(comp, 50), comp_p95=pct(comp, 95), comp_p99=pct(comp, 99))
            for st in ("accepted_to_published", "published_to_decided", "decided_to_applied", "applied_to_completed", "accepted_to_completed"):
                x = db.get("stages_ms", {}).get(st, {})
                r[st + "_p50"], r[st + "_p95"], r[st + "_p99"] = x.get("p50"), x.get("p95"), x.get("p99")
                r[st + "_neg"] = x.get("negative_count")
        r["completed_per_s"] = (r["completed"] / (r["duration_s"] + r["drain_s"])) if r.get("completed") else None
        k = col.get("counters", {})
        r.update(retries=num(k.get("retries")), duplicates=num(k.get("duplicates")),
                 dead_lettered=num(k.get("dead_lettered")), reconciliation=num(k.get("reconciliation")),
                 cpu_mean=num(col.get("host_cpu_percent", {}).get("mean")), cpu_peak=num(col.get("host_cpu_percent", {}).get("peak")),
                 mem_mean_gb=(num(col.get("host_memory_used_bytes", {}).get("mean")) or 0) / 1e9,
                 mem_peak_gb=(num(col.get("host_memory_used_bytes", {}).get("peak")) or 0) / 1e9,
                 db_conn_mean=num(col.get("db_connections", {}).get("mean")), db_conn_peak=num(col.get("db_connections", {}).get("peak")),
                 redis_ms=(num(col.get("redis_mean_latency_us", {}).get("value")) or 0) / 1000.0 if num(col.get("redis_mean_latency_us", {}).get("value")) is not None else None,
                 peak_queue=num(col.get("peak_queue_depth", {}).get("per_queue", {}).get("OrderPlaced")),
                 oldest_s=num(col.get("peak_oldest_age_seconds", {}).get("per_queue", {}).get("OrderPlaced")))
        br = col.get("broker_rates") or {}
        for key in ("publish", "deliver_get", "ack"):
            v = br.get(key) if isinstance(br, dict) else None
            r["broker_" + key] = num(v.get("mean")) if isinstance(v, dict) else num(v)
        # from the samples: Outbox backlog (Order Service plus the largest Inventory gauge, because every
        # Inventory replica reports the whole shared table), Worker dead letters
        ob = defaultdict(float)
        inv_ob2 = {}
        wdl = []
        bpw = []
        load_cpu = []
        proc_cpu = defaultdict(list)
        series = defaultdict(dict)
        with open(os.path.join(b, "samples.csv"), encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                v = num(row["value"])
                if v is None:
                    continue
                t = row["utc_time"]
                if row["name"] == "flashsale_outbox_unpublished":
                    if "service=inventory-service" in row["labels"]:
                        inv_ob2[t] = max(inv_ob2.get(t, 0.0), v)
                    else:
                        ob[t] += v
                elif row["name"] == "flashsale_process_worker_dead_lettered_total":
                    wdl.append(v)
                elif row["name"] == "flashsale_consumer_backpressure_waits_total":
                    bpw.append(v)
                elif row["name"] in ("messages_ready", "messages_unacknowledged") and row["labels"].startswith("queue="):
                    q = row["labels"][6:]
                    if q == "OrderPlaced":
                        series["orderplaced"][t] = series["orderplaced"].get(t, 0) + v
                    if not q.endswith(".dlq") and ".retry." not in q:
                        series["mainqueues"][t] = series["mainqueues"].get(t, 0) + v
                elif row["name"] == "flashsale_orders_accepted_total":
                    series["acc"][t] = series["acc"].get(t, 0) + v
                elif row["name"] == "flashsale_orders_outcome_total" and re.search(r'outcome="?(Completed|Rejected)"?(;|$)', row["labels"]):
                    series["done"][t] = series["done"].get(t, 0) + v
                elif row["name"] == "process_cpu_seconds_total":
                    # one counter per .NET process; Inventory replicas differ by their instance label
                    svc = row["labels"].split(";")[0].replace("service=", "")
                    proc_cpu[(svc, row["labels"])].append((to_epoch(t) * 1000, v))
                elif row["name"] == "cpu_percent":
                    series["cpu"][t] = v
                    tt = datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp() * 1000
                    if m["load"]["first_ms"] <= tt <= m["load"]["last_ms"]:
                        load_cpu.append(v)
        for t, v in inv_ob2.items():
            ob[t] += v
        r["outbox_peak"] = max(ob.values()) if ob else None
        r["cpu_load_mean"] = statistics.mean(load_cpu) if load_cpu else None
        # where the CPU goes during the load window: each process's CPU-seconds counter
        # between its first and last sample inside the window, as a share of the whole
        # host (HOST_VCPUS cores = 100 %), the same scale as the host CPU column.
        # "Infrastructure" is host CPU minus the three services: PostgreSQL, RabbitMQ,
        # Redis, Nginx, the collector and the OS.
        lo_ms, hi_ms = m["load"]["first_ms"], m["load"]["last_ms"]
        share = defaultdict(float)
        for (svc, _), pts in proc_cpu.items():
            win = sorted(p for p in pts if lo_ms <= p[0] <= hi_ms)
            if len(win) >= 2 and win[-1][0] > win[0][0]:
                cores = (win[-1][1] - win[0][1]) / ((win[-1][0] - win[0][0]) / 1000.0)
                share[svc] += cores / HOST_VCPUS * 100.0
        for svc, f in (("order-service", "cpu_order"), ("inventory-service", "cpu_inventory"), ("process-worker", "cpu_worker")):
            r[f] = share.get(svc)
        svc_sum = sum(share.values()) if share else None
        r["cpu_services"] = svc_sum
        r["cpu_infra"] = (r["cpu_load_mean"] - svc_sum) if (svc_sum is not None and r["cpu_load_mean"] is not None) else None
        # orders decided (Completed or Rejected) per second inside the load window,
        # unlike completed_per_s, whose divisor includes the drain
        dwin = sorted((to_epoch(t) * 1000, v) for t, v in series["done"].items() if lo_ms <= to_epoch(t) * 1000 <= hi_ms)
        r["done_load_per_s"] = ((dwin[-1][1] - dwin[0][1]) / ((dwin[-1][0] - dwin[0][0]) / 1000.0)
                                if len(dwin) >= 2 and dwin[-1][0] > dwin[0][0] else None)
        if m["config"] == "C1":
            # C1 decides each order inside its request and exports no outcome counter
            r["done_load_per_s"] = r["accepted"] / r["duration_s"] if r.get("accepted") else None
        r["accepted_per_s"] = (r["accepted"] / r["duration_s"]) if r.get("accepted") else None
        r["worker_dead_lettered"] = (max(wdl) - min(wdl)) if wdl else None
        # only the fixed Worker exports the back-pressure counter (None = not exported)
        r["backpressure_waits"] = (max(bpw) - min(bpw)) if bpw else None
        r["worker_version"] = o.get("worker_version") or ""
        r["worker_image"] = o.get("worker_image") or ""
        hp = os.path.join(mdir, rid, "host-post.log")
        hpt = open(hp, encoding="utf-8-sig", errors="replace").read() if os.path.exists(hp) else ""
        mm = re.search(r"reconciliation by state:([^\r\n]*)", hpt)
        states = dict(re.findall(r"(\w+)=(\d+)", mm.group(1))) if mm else {}
        r["recon_by_state"] = " ".join(f"{k}={v}" for k, v in sorted(states.items())) if mm else None
        r["recon_logged"] = sum(int(v) for v in states.values()) if mm else None
        r["_outbox"] = dict(ob)
        r["_series"] = series
        # after the load: every sample as seconds since the last submission; unfinished
        # orders = accepted - (completed + rejected), both counted from the run's first sample
        end = m["load"]["last_ms"] / 1000.0
        ts = sorted(set(series["acc"]) & set(series["done"]))
        rec = []
        if ts:
            a0, d0 = series["acc"][ts[0]], series["done"][ts[0]]
            for t in sorted(set(ts) | set(ob) | set(series["mainqueues"])):
                x = datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp() - end
                unf = (series["acc"][t] - a0) - (series["done"][t] - d0) if t in series["acc"] and t in series["done"] else None
                rec.append((x, unf, ob.get(t), series["mainqueues"].get(t)))
        r["_recovery"] = rec
        at_end = [p for p in rec if p[0] <= 0]
        last = at_end[-1] if at_end else (None, None, None, None)
        r["unfinished_at_end"], r["outbox_at_end"], r["queues_at_end"] = last[1], last[2], last[3]
        after = [p for p in rec if p[0] > 0]
        r["queues_peak_after"] = max((p[3] for p in after if p[3] is not None), default=None)
        # seconds after the load until unfinished orders first fall to 1 % of their count at the end
        r["backlog_1pct_s"] = None
        if r["unfinished_at_end"]:
            hit = [p[0] for p in after if p[1] is not None and p[1] <= 0.01 * r["unfinished_at_end"]]
            r["backlog_1pct_s"] = min(hit) if hit else None
        r["waited_reconciliation"] = bool((r.get("dead_lettered") or 0) > 0 and r["drain_s"] > 200)
        r["_jtl"] = os.path.join(tmp, rep, "jtl", rid, "raw.jtl")
        runs.append(r)

assert len(runs) == (18 if (SUPP or BP) else 66), len(runs)

if BP:
    # Per run and per (Worker version, cell): the measures of docs/week14-backpressure-fix.md.
    bp_fields = ["worker_dead_lettered", "backpressure_waits", "reconciliation", "recon_logged", "drain_s", "backlog_1pct_s",
                 "comp_p95", "jtl_2xx", "n503", "n429", "sold", "achieved", "api_p95"]
    for r in runs:
        assert r["worker_version"] in ("frozen", "fix"), r["run_id"]
        assert r["all_hold"] and r["status"] == "PASS", r["run_id"]
    cols = ["rep", "run_id", "worker_version", "worker_image", "config", "replicas", "rate", "status", "all_hold",
            "recon_by_state"] + bp_fields
    with open(os.path.join(out, "runs.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in sorted(runs, key=lambda x: (x["rep"], x["worker_version"] != "frozen", x["config"], x["rate"])):
            w.writerow([r.get(c) for c in cols])
    bp_order = [("C3", 1, 200), ("C3", 1, 400), ("C4", 1, 400)]
    groups = defaultdict(list)
    for r in runs:
        groups[(r["worker_version"], r["config"], r["replicas"], r["rate"])].append(r)

    def agg(rs, f, scale=1.0):
        v = [x[f] / scale for x in rs if x.get(f) is not None]
        return (statistics.median(v), min(v), max(v)) if v else None

    def show(t, dec=0):
        if t is None:
            return "n/a"
        med, lo, hi = t
        s = f"{med:,.{dec}f}"
        return s + (f" ({lo:,.{dec}f}--{hi:,.{dec}f})" if round(lo, dec) != round(hi, dec) else "")

    def pct99(rs):
        # the 99 % done time needs a collector sample after the backlog fell to 1 %; a fast
        # drain can end before that sample, so the number of runs measured is shown
        k = sum(1 for x in rs if x.get("backlog_1pct_s") is not None)
        return show(agg(rs, "backlog_1pct_s")) + ("" if k == len(rs) else f" [{k} of {len(rs)}]") if k else "n/a"

    with open(os.path.join(out, "cells.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["worker_version", "config", "replicas", "rate", "runs"] + [f"{x}_{y}" for x in bp_fields for y in ("median", "min", "max")])
        for k in bp_order:
            for ver in ("frozen", "fix"):
                rs = groups[(ver,) + k]
                w.writerow([ver, *k, len(rs)] + [v for x in bp_fields for v in (agg(rs, x) or (None, None, None))])
    lines = [r"\begin{tabular}{llrrrrrrr}", r"\toprule",
             r"\rowcolor{gray!15} \textbf{CELL} & \textbf{WORKER} & \textbf{DEAD-LETTERED} & \textbf{BACK-PRESSURE WAITS} & \textbf{RECONCILIATION} & \textbf{DRAIN (s)} & \textbf{99\,\% DONE (s)} & \textbf{COMPLETION P95 (s)} & \textbf{CHECKS} \\",
             r"\midrule"]
    for k in bp_order:
        for ver in ("frozen", "fix"):
            rs = groups[(ver,) + k]
            bp = show(agg(rs, "backpressure_waits")) if ver == "fix" else "not exported"
            lines.append(f"{k[0]}, {k[2]}/s & {ver} & {show(agg(rs, 'worker_dead_lettered'))} & {bp} & {show(agg(rs, 'recon_logged'))} & "
                         f"{show(agg(rs, 'drain_s'))} & {pct99(rs)} & {show(agg(rs, 'comp_p95', 1000.0), 1)} & "
                         f"{sum(1 for x in rs if x['all_hold'])}/{len(rs)} \\\\")
        if k != bp_order[-1]:
            lines.append(r"\addlinespace[2pt]")
    lines += [r"\bottomrule", r"\end{tabular}"]
    open(os.path.join(out, "tab-backpressure.tex"), "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
    print("back-pressure tables ->", out)
    sys.exit(0)

# ------------------------------------------------------------------ per cell
FIELDS = ["achieved", "accepted", "completed", "completed_per_s", "drain_s", "api_p50", "api_p95", "api_p99", "api_max",
          "dec_p50", "dec_p95", "dec_p99", "comp_p50", "comp_p95", "comp_p99", "overload_pct", "error_pct",
          "reserved_pct", "stock_rej_pct", "retries", "duplicates", "dead_lettered", "worker_dead_lettered", "reconciliation",
          "outbox_peak", "peak_queue", "oldest_s", "cpu_mean", "cpu_load_mean", "accepted_per_s", "cpu_peak", "mem_mean_gb", "mem_peak_gb",
          "unfinished_at_end", "outbox_at_end", "queues_at_end", "queues_peak_after", "backlog_1pct_s",
          "db_conn_mean", "db_conn_peak", "redis_ms",
          "cpu_order", "cpu_inventory", "cpu_worker", "cpu_services", "cpu_infra", "done_load_per_s"] + \
         [f"{st}_{q}" for st in ("accepted_to_published", "published_to_decided", "decided_to_applied", "applied_to_completed", "accepted_to_completed") for q in ("p50", "p95", "p99", "neg")]
cells = defaultdict(list)
for r in runs:
    cells[(r["config"], r["replicas"], r["rate"])].append(r)
cellrows = {}
for key, rs in cells.items():
    c = {"n": len(rs)}
    for f in FIELDS:
        vals = [x.get(f) for x in rs if x.get(f) is not None]
        c[f] = (statistics.median(vals), min(vals), max(vals)) if vals else None
    cellrows[key] = c

order = [(cfg, n, rate) for cfg, n, _, _, _ in SERIES for rate in (50, 100, 200, 400) if (cfg, n, rate) in cells]
with open(os.path.join(out, "runs.csv"), "w", encoding="utf-8", newline="") as f:
    cols = ["rep", "run_id", "config", "replicas", "rate", "status", "validator_exit", "all_hold", "sold", "submissions", "jtl_2xx", "n429", "n503", "other"] + FIELDS
    cols += ["accepted_window"]
    if SUPP:
        cols += ["stock", "final_stock", "jtl_submissions"]
    w = csv.writer(f)
    w.writerow(cols)
    for r in sorted(runs, key=lambda x: (order.index((x["config"], x["replicas"], x["rate"])), x["rep"])):
        w.writerow([r.get(c) for c in cols])
with open(os.path.join(out, "cells.csv"), "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["config", "replicas", "rate", "runs"] + [f"{x}_{y}" for x in FIELDS for y in ("median", "min", "max")])
    for key in order:
        c = cellrows[key]
        w.writerow(list(key) + [c["n"]] + [v for x in FIELDS for v in (c[x] if c[x] else (None, None, None))])


# ------------------------------------------------------------------ LaTeX tables
def label(cfg, n):
    return cfg if cfg != "C4" else f"C4, {n} cons."


def fmt(c, f, dec=0, rng=True, scale=1.0):
    v = c.get(f)
    if v is None:
        return "n/a"
    med, lo, hi = (x / scale for x in v)
    s = f"{med:,.{dec}f}"
    if rng and (round(lo, dec) != round(hi, dec)):
        s += f" ({lo:,.{dec}f}--{hi:,.{dec}f})"
    return s


def write_table(name, header, colspec, rowfn, keys=order):
    lines = [r"\begin{tabular}{" + colspec + "}", r"\toprule", header + r" \\", r"\midrule"]
    prev = None
    for key in keys:
        if prev and (key[0], key[1]) != (prev[0], prev[1]):
            lines.append(r"\addlinespace[2pt]")
        lines.append(rowfn(key, cellrows[key]) + r" \\")
        prev = key
    lines += [r"\bottomrule", r"\end{tabular}"]
    open(os.path.join(out, name), "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")


def cellname(key):
    return f"{label(key[0], key[1])} & {key[2]}"


if SUPP:
    # One table for the 18 supplementary runs, one comparing the anchor cell with the
    # official C2 100/s cell, and a small CSV of the numbers the report states.
    def rmed(rs, f):
        v = [x[f] for x in rs if x.get(f) is not None]
        return (statistics.median(v), min(v), max(v)) if v else None

    for r in runs:
        # accepted = 2xx submissions, which equals run-matrix's database count (db_accepted)
        # in every run; the extractor's accepted_count is limited to the load window
        r["accepted_all"] = r["jtl_2xx"]
        r["rejected_orders"] = (r["accepted_all"] - r["sold"]) if r.get("sold") is not None else None
        r["comp_p95_s"] = r["comp_p95"] / 1000.0 if r.get("comp_p95") is not None else None
    supp_order = [("C1", 1, 400), ("C1", 1, 200), ("C2", 1, 200), ("C3", 1, 200), ("C2", 1, 100), ("C2", 1, 400)]
    lines = [r"\begin{tabular}{llrrrrrrrrr}", r"\toprule",
             r"\rowcolor{gray!15} \textbf{CONFIG.} & \textbf{RATE} & \textbf{STOCK} & \textbf{ACHIEVED} & \textbf{ACCEPTED} & \textbf{API P95 (ms)} & \textbf{SOLD} & \textbf{REJECTED} & \textbf{STOCK LEFT} & \textbf{COMPLETION P95 (s)} & \textbf{CHECKS} \\",
             r"\midrule"]
    for k in supp_order:
        rs = cells[k]
        c = {f: rmed(rs, f) for f in ("achieved", "accepted_all", "api_p95", "sold", "rejected_orders", "final_stock", "comp_p95_s")}
        stock = rs[0]["stock"]
        held = sum(1 for r in rs if r["all_hold"] and r["status"] == "PASS")
        comp = fmt(c, "comp_p95_s", 1) if k[0] != "C1" else "n/a"
        # ranges are kept for the columns the text quotes; the rest show the median only
        lines.append(f"{k[0]} & {k[2]} & {stock:,} & {fmt(c, 'achieved', 1, False)} & {fmt(c, 'accepted_all')} & {fmt(c, 'api_p95')} & "
                     f"{fmt(c, 'sold', 0, False)} & {fmt(c, 'rejected_orders')} & {fmt(c, 'final_stock', 0, False)} & {comp} & {held}/{len(rs)} \\\\")
        if k == ("C3", 1, 200):
            lines.append(r"\addlinespace[2pt]")
    lines += [r"\bottomrule", r"\end{tabular}"]
    open(os.path.join(out, "tab-supplementary.tex"), "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
    # anchor: the same cell (C2, 100/s, stock 100,000) on 5 and 6 November
    off = {(c["config"], int(c["replicas"]), int(c["rate"])): c for c in csv.DictReader(open(os.path.join(here, "official", "cells.csv"), encoding="utf-8"))}
    oc = off[("C2", 1, 100)]
    sc = cellrows[("C2", 1, 100)]

    def ofmt(f, dec=0, scale=1.0):
        med, lo, hi = (float(oc[f + s]) / scale for s in ("_median", "_min", "_max"))
        s = f"{med:,.{dec}f}"
        return s + (f" ({lo:,.{dec}f}--{hi:,.{dec}f})" if round(lo, dec) != round(hi, dec) else "")

    rows = [("Achieved rate (/s)", "achieved", 1, 1.0), ("Done/s in load", "done_load_per_s", 1, 1.0),
            ("API p95 (ms)", "api_p95", 0, 1.0), ("Completion p95 (s)", "comp_p95", 1, 1000.0),
            ("Drain (s)", "drain_s", 0, 1.0), ("Host CPU in load (\\%)", "cpu_load_mean", 0, 1.0)]
    lines = [r"\begin{tabular}{lrr}", r"\toprule", r"\rowcolor{gray!15} \textbf{C2 AT 100/s} & \textbf{OFFICIAL RUNS} & \textbf{SUPPLEMENTARY RUNS} \\", r"\midrule"]
    for nm, f, dec, sc_ in rows:
        lines.append(f"{nm} & {ofmt(f, dec, sc_)} & {fmt(sc, f, dec, True, sc_)} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    open(os.path.join(out, "tab-supp-anchor.tex"), "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
    print("supplementary tables ->", out)
    sys.exit(0)

write_table("tab-api.tex", r"\rowcolor{gray!15} \textbf{CONFIG.} & \textbf{RATE} & \textbf{ACHIEVED (/s)} & \textbf{P50} & \textbf{P95} & \textbf{P99}", "llrrrr",
            lambda k, c: f"{cellname(k)} & {fmt(c, 'achieved', 1, False)} & {fmt(c, 'api_p50')} & {fmt(c, 'api_p95')} & {fmt(c, 'api_p99')}")
write_table("tab-decision.tex", r"\rowcolor{gray!15} \textbf{CONFIG.} & \textbf{RATE} & \multicolumn{2}{c}{\textbf{STOCK DECISION}} & \multicolumn{2}{c}{\textbf{COMPLETION}} \\ \cmidrule(lr){3-4}\cmidrule(lr){5-6}" + "\n" + r"\rowcolor{gray!15}  & & \textbf{P50} & \textbf{P95} & \textbf{P50} & \textbf{P95}", "llrrrr",
            lambda k, c: f"{cellname(k)} & {fmt(c, 'dec_p50', 3 if k[0] == 'C1' else 1, True, 1000)} & {fmt(c, 'dec_p95', 3 if k[0] == 'C1' else 1, True, 1000)} & {fmt(c, 'comp_p50', 1, True, 1000)} & {fmt(c, 'comp_p95', 1, True, 1000)}")
write_table("tab-throughput.tex", r"\rowcolor{gray!15} \textbf{CONFIG.} & \textbf{RATE} & \textbf{ACHIEVED} & \textbf{ACCEPTED} & \textbf{DONE/s IN LOAD} & \textbf{99\,\% DONE (s)} & \textbf{COMPLETED/s$^{*}$} & \textbf{OVERLOAD REJ. \%}", "llrrrrrr",
            lambda k, c: f"{cellname(k)} & {fmt(c, 'achieved', 1, False)} & {fmt(c, 'accepted')} & {fmt(c, 'done_load_per_s', 1)} & "
                         f"{fmt(c, 'backlog_1pct_s') if k[0] != 'C1' else '0'} & {fmt(c, 'completed_per_s', 1) if k[0] != 'C1' else 'n/a'} & {fmt(c, 'overload_pct', 1)}")
# the two columns dropped from the table must stay constant, or the caption would be wrong
assert all(r.get("reserved_pct") == 100.0 for r in runs), "reserved share is no longer 100 % in every run"
assert all(r.get("error_pct") == 0.0 for r in runs), "some run had errors"
write_table("tab-overload.tex", r"\rowcolor{gray!15} \textbf{CONFIG.} & \textbf{RATE} & \textbf{PEAK QUEUE} & \textbf{OLDEST (s)} & \textbf{OUTBOX PEAK} & \textbf{DRAIN (s)}", "llrrrr",
            lambda k, c: f"{cellname(k)} & {fmt(c, 'peak_queue')} & {fmt(c, 'oldest_s')} & {fmt(c, 'outbox_peak')} & {fmt(c, 'drain_s')}",
            keys=[k for k in order if k[0] != "C1"])
write_table("tab-reliability.tex", r"\rowcolor{gray!15} \textbf{CONFIG.} & \textbf{RATE} & \textbf{RETRIES} & \textbf{DUPLICATES} & \textbf{DEAD-LETTERED} & \textbf{RECONCILIATION}", "llrrrr",
            lambda k, c: f"{cellname(k)} & {fmt(c, 'retries')} & {fmt(c, 'duplicates')} & {fmt(c, 'dead_lettered')} & {fmt(c, 'reconciliation')}",
            keys=[k for k in order if k[0] != "C1"])
write_table("tab-resources.tex", r"\rowcolor{gray!15} \textbf{CONFIG.} & \textbf{RATE} & \textbf{CPU IN LOAD \%} & \textbf{CPU PEAK \%} & \textbf{RAM (GB)} & \textbf{DB CONNS} & \textbf{REDIS (ms)}", "llrrrrr",
            lambda k, c: f"{cellname(k)} & {fmt(c, 'cpu_load_mean')} & {fmt(c, 'cpu_peak', 0, False)} & {fmt(c, 'mem_peak_gb', 1, False)} & {fmt(c, 'db_conn_peak', 0, False)} & {fmt(c, 'redis_ms', 2, False) if k[0] != 'C1' else 'n/a'}")
write_table("tab-cpu.tex", r"\rowcolor{gray!15} \textbf{CONFIG.} & \textbf{RATE} & \textbf{HOST} & \textbf{ORDER SVC.} & \textbf{INVENTORY} & \textbf{WORKER} & \textbf{INFRASTRUCTURE}", "llrrrrr",
            lambda k, c: f"{cellname(k)} & {fmt(c, 'cpu_load_mean')} & {fmt(c, 'cpu_order')} & {fmt(c, 'cpu_inventory')} & {fmt(c, 'cpu_worker')} & {fmt(c, 'cpu_infra')}")
stage_keys = [k for k in order if k[0] == "C2"]
lines = [r"\begin{tabular}{lrrrr}", r"\toprule", r"\rowcolor{gray!15} \textbf{STAGE} & \textbf{RATE} & \textbf{P50} & \textbf{P95} & \textbf{NEGATIVE} \\", r"\midrule"]
names = [("accepted_to_published", r"Accepted $\to$ published"), ("published_to_decided", r"Published $\to$ decided"),
         ("decided_to_applied", r"Decided $\to$ applied"), ("applied_to_completed", r"Applied $\to$ completed"),
         ("accepted_to_completed", r"Accepted $\to$ completed")]
for st, nm in names:
    for k in stage_keys:
        c = cellrows[k]
        lines.append(f"{nm} & {k[2]} & {fmt(c, st + '_p50', 1, True, 1000)} & {fmt(c, st + '_p95', 1, True, 1000)} & {fmt(c, st + '_neg', 0, False)} \\\\")
    if st != "accepted_to_completed":
        lines.append(r"\addlinespace[2pt]")
lines += [r"\bottomrule", r"\end{tabular}"]
open(os.path.join(out, "tab-stages.tex"), "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
# correctness: runs that passed each validator check, per configuration
ck = [("0b", "0b. Run isolation (no data from before the run)"), ("1", "1. Available inventory $\\ge 0$"),
      ("2", "2. Successful reservations $\\le$ initial inventory"), ("3", "3. One reservation per order (at most one successful reservation)"),
      ("4", "4. A duplicate message never deducts twice"), ("5", "5. Accepted orders terminal; the states add up to the accepted orders"),
      ("6", "6. Queue bound off (C1, C2 only)"), ("7", "7. Status history complete (one downstream result applied per order)")]
groups = [("C1", lambda r: r["config"] == "C1"), ("C2", lambda r: r["config"] == "C2"), ("C3", lambda r: r["config"] == "C3"),
          ("C4", lambda r: r["config"] == "C4")]
lines = [r"\begin{tabular}{p{6.6cm}cccc}", r"\toprule", r"\rowcolor{gray!15} \textbf{CHECK} & \textbf{C1} & \textbf{C2} & \textbf{C3} & \textbf{C4} \\", r"\midrule"]
for cid, nm in ck:
    cellsx = []
    for g, fn in groups:
        rs = [r for r in runs if fn(r)]
        st = [r["checks"].get(cid) for r in rs]
        if all(x in (None, "NOT APPLICABLE") for x in st):
            cellsx.append("n/a")
        else:
            cellsx.append(f"{sum(1 for x in st if x == 'PASS')}/{len(rs)}")
    lines.append(f"{nm} & " + " & ".join(cellsx) + r" \\")
lines.append(r"\midrule")
cellsx = []
for g, fn in groups:
    rs = [r for r in runs if fn(r)]
    cellsx.append(f"{sum(1 for r in rs if r['all_hold'])}/{len(rs)}")
lines.append(r"All checks hold (validator exit 0) & " + " & ".join(cellsx) + r" \\")
over = []
for g, fn in groups:
    rs = [r for r in runs if fn(r)]
    over.append(str(max(max(0, (r["sold"] or 0) - 100000) for r in rs)))
lines.append(r"Units over-sold (worst run) & " + " & ".join(over) + r" \\")
lines += [r"\bottomrule", r"\end{tabular}"]
open(os.path.join(out, "tab-correctness.tex"), "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")


# ------------------------------------------------------------------ figures
def save(fig, name):
    fig.savefig(os.path.join(out, name + ".png"), dpi=200, bbox_inches="tight")
    fig.savefig(os.path.join(out, name + ".pdf"), bbox_inches="tight", metadata={"CreationDate": None})
    plt.close(fig)


def style(ax):
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


rates = [50, 100, 200, 400]
# 1. API latency p95 per cell: each run a point, the median a line (log scale: values span 10 ms to seconds)
fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.8), sharey=True)
for ax, (fld, title) in zip(axes, [("api_p50", "API latency p50"), ("api_p95", "API latency p95")]):
    for i, (cfg, n, lab, col, mk) in enumerate(SERIES):
        xs, meds = [], []
        for rate in rates:
            rs = cells.get((cfg, n, rate))
            if not rs:
                continue
            x = math.log2(rate) + (i - 2.5) * 0.04
            for r in rs:
                ax.scatter(x, r[fld], s=16, color=col, marker=mk, alpha=0.55, linewidths=0, zorder=3)
            xs.append(x)
            meds.append(statistics.median(r[fld] for r in rs))
        ax.plot(xs, meds, color=col, linewidth=2, marker=mk, markersize=7, label=lab, zorder=4,
                markeredgecolor="white", markeredgewidth=1)
    ax.set_yscale("log")
    ax.set_xticks([math.log2(r) for r in rates], [str(r) for r in rates])
    ax.set_xlabel("Requested rate (req/s)")
    ax.set_title(title)
    style(ax)
axes[0].set_ylabel("ms (log scale)")
handles, labels = axes[0].get_legend_handles_labels()
fig.legend(handles, labels, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, -0.16))
save(fig, "fig-latency")

# 2. C4 replicas: completed throughput, drain, host CPU against the replica count
fig, axes = plt.subplots(1, 3, figsize=(7.4, 3.3))
rate_cols = {50: "#2a78d6", 100: "#eb6834", 200: "#1baf7a", 400: "#eda100"}
rate_mk = {50: "o", 100: "s", 200: "^", 400: "D"}
for ax, (fld, title, unit) in zip(axes, [("accepted_per_s", "Accepted orders", "orders/s"),
                                         ("comp_p95", "Completion latency p95", "s"), ("cpu_load_mean", "Host CPU during the load", "%")]):
    for rate in rates:
        xs, meds = [], []
        for n in (1, 2, 4):
            rs = cells.get(("C4", n, rate), [])
            vals = [r[fld] / (1000.0 if fld == "comp_p95" else 1.0) for r in rs if r.get(fld) is not None]
            if not vals:
                continue
            for v in vals:
                ax.scatter(n, v, s=14, color=rate_cols[rate], marker=rate_mk[rate], alpha=0.5, linewidths=0, zorder=3)
            xs.append(n)
            meds.append(statistics.median(vals))
        ax.plot(xs, meds, color=rate_cols[rate], marker=rate_mk[rate], linewidth=2, markersize=7, label=f"{rate}/s",
                markeredgecolor="white", markeredgewidth=1, zorder=4)
    ax.set_xticks([1, 2, 4])
    ax.set_xlabel("Inventory consumers")
    ax.set_ylabel(unit)
    ax.set_title(title)
    style(ax)
handles, labels = axes[0].get_legend_handles_labels()
fig.legend(handles, labels, title="Requested rate", loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, -0.2))
fig.tight_layout()
save(fig, "fig-replicas")


# 3. one run over time per panel: C2 at 200/s and C3 at 400/s, repeat 1
def per_second(jtl):
    acc, ref = defaultdict(int), defaultdict(int)
    t0 = None
    with open(jtl, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if "submit" not in row["label"]:
                continue
            ts = int(row["timeStamp"]) + int(row["elapsed"])
            t0 = ts if t0 is None else min(t0, ts)
            sec = ts // 1000
            if re.fullmatch(r"2\d\d", row["responseCode"]):
                acc[sec] += 1
            else:
                ref[sec] += 1
    return acc, ref


picks =[("C2", 1, 200), ("C3", 1, 400)]
fig, axes = plt.subplots(2, 2, figsize=(7.6, 5.8), sharex="col")
for col_i, key in enumerate(picks):
    r = [x for x in cells[key] if x["rep"] == 1][0]
    acc, ref = per_second(r["_jtl"])
    start = min(list(acc) + list(ref))
    ax = axes[0][col_i]
    xs = sorted(set(acc) | set(ref))
    ax.plot([x - start for x in xs], [acc.get(x, 0) for x in xs], color="#2a78d6", linewidth=1.6, label="Accepted (2xx)")
    ax.plot([x - start for x in xs], [ref.get(x, 0) for x in xs], color="#eb6834", linewidth=1.6, label="Refused (429/503)")
    ax.set_title(f"{label(key[0], key[1])} at {key[2]}/s, repeat 1:\nresponses per second")
    ax.set_ylabel("per second")
    style(ax)
    ax = axes[1][col_i]
    q = r["_series"].get("orderplaced", {})
    ts = sorted(q)
    ax.plot([to_epoch(t) - start for t in ts], [q[t] for t in ts], color="#1baf7a", linewidth=1.6, label="OrderPlaced queue")
    ob = r["_outbox"]
    ts2 = sorted(ob)
    ax.plot([to_epoch(t) - start for t in ts2], [ob[t] for t in ts2], color="#e87ba4", linewidth=1.6, label="Outbox unpublished")
    ax.axvline(r["duration_s"], color="#8a8a85", linewidth=1, linestyle="--")
    # the marker's label sits just above the panel, clear of the curves and the axis labels
    ax.text(r["duration_s"], 1.02, "load ends", color="#5c5b56", fontsize=10.5, va="bottom", ha="center",
            transform=ax.get_xaxis_transform())
    ax.set_xlabel("seconds from the first submission")
    ax.set_ylabel("messages / rows")
    style(ax)
# one legend for all four panels, below them, so that no key covers a curve
h0, l0 = axes[0][0].get_legend_handles_labels()
h1, l1 = axes[1][0].get_legend_handles_labels()
fig.legend(h0 + h1, l0 + l1, loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, -0.01), fontsize=10)
fig.tight_layout(rect=(0, 0.06, 1, 1))
save(fig, "fig-timeline")
# 4. recovery after overload: the 200 and 400/s cells of C2 to C4 (every one offers
#    more than the backend completes, about 50-66 orders/s). Time to stable is the
#    matrix drain (the freeze's Drain definition). A run whose orders wait for the
#    300 s reconciliation of Confirmed/Processing orders is marked.
rec_keys = [k for k in order if k[0] != "C1" and k[2] in (200, 400)]
lines = [r"\begin{tabular}{llrrrrrl}", r"\toprule",
         r"\rowcolor{gray!15} \textbf{CONFIG.} & \textbf{RATE} & \textbf{UNFINISHED} & \textbf{OUTBOX} & \textbf{QUEUES} & \textbf{99\,\% DONE (s)} & \textbf{STABLE (s)} & \textbf{RECONC.} \\", r"\midrule"]
prev = None
for k in rec_keys:
    if prev and (k[0], k[1]) != (prev[0], prev[1]):
        lines.append(r"\addlinespace[2pt]")
    c = cellrows[k]
    w = sum(1 for r in cells[k] if r["waited_reconciliation"])
    lines.append(f"{cellname(k)} & {fmt(c, 'unfinished_at_end')} & {fmt(c, 'outbox_at_end')} & {fmt(c, 'queues_peak_after')} & {fmt(c, 'backlog_1pct_s')} & {fmt(c, 'drain_s')} & {w}/{len(cells[k])} \\\\")
    prev = k
lines += [r"\bottomrule", r"\end{tabular}"]
open(os.path.join(out, "tab-recovery.tex"), "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")

panels = [("unfinished", 1, "Unfinished orders"), ("outbox", 2, "Unpublished Outbox rows"), ("queues", 3, "Messages in main queues")]
rep_cols = {1: "#2a78d6", 2: "#eb6834", 3: "#1baf7a"}
from matplotlib.lines import Line2D


def recovery_figure(keys, name, legend):
    # Drawn 7.4 in wide and placed at the text width: the 10.5-11 pt text below prints at about 9 pt.
    fig, axes = plt.subplots(len(keys), 3, figsize=(7.4, 1.4 * len(keys) + 1.0), sharex=True, sharey="col",
                             squeeze=False)
    for j, k in enumerate(keys):
        for r in sorted(cells[k], key=lambda x: x["rep"]):
            pts = [p for p in r["_recovery"] if -5 <= p[0] <= 360]
            for i, (_, idx, _) in enumerate(panels):
                xs = [p[0] for p in pts if p[idx] is not None]
                ys = [p[idx] for p in pts if p[idx] is not None]
                axes[j][i].plot(xs, ys, color=rep_cols[r["rep"]], linewidth=1.2,
                                linestyle="--" if r["waited_reconciliation"] else "-")
        axes[j][0].set_ylabel(f"{label(k[0], k[1])}\n{k[2]}/s", fontsize=10.5, rotation=0, ha="right", va="center")
        for i in range(3):
            style(axes[j][i])
            axes[j][i].axvline(300, color="#c3c2b7", linewidth=0.8, linestyle=":")
            axes[j][i].tick_params(labelsize=10)
    for i, (_, _, nm) in enumerate(panels):
        axes[0][i].set_title(nm, fontsize=11)
        axes[-1][i].set_xlabel("seconds after the load", fontsize=10.5)
    bottom = 0
    if legend:
        handles = [Line2D([0], [0], color=rep_cols[n], linewidth=1.6, label=f"repeat {n}") for n in (1, 2, 3)] + \
                  [Line2D([0], [0], color="#5c5b56", linewidth=1.6, linestyle="--", label="waited for the 300 s reconciliation"),
                   Line2D([0], [0], color="#c3c2b7", linewidth=1, linestyle=":", label="300 s after the load")]
        fig.legend(handles=handles, loc="lower center", ncol=2, frameon=False, bbox_to_anchor=(0.5, -0.01), fontsize=10.5)
        bottom = 0.75 / (1.4 * len(keys) + 1.0)
    fig.tight_layout(rect=(0, bottom, 1, 1))
    save(fig, name)


# the whole set, and the two parts placed in the report (first five cells, last four with the legend)
recovery_figure(rec_keys, "fig-recovery", True)
recovery_figure(rec_keys[:5], "fig-recovery-part1", False)
recovery_figure(rec_keys[5:], "fig-recovery-part2", True)
print("runs", len(runs), "cells", len(cellrows), "->", out)
