"""Gate 2 PoC scoring: wrist-only, thigh-only and fused error for each scripted run.

Each run is one file the watch wrote on its SD card (/fusion/S00xx.csv): hold BOOT on the
watch before the run starts, which opens a new file. The plan is lined up with the run by
the moment the wearer stands up after the sitting phase, found from the thigh tilt (a
physical signal, not a classifier output); --no-align uses the file start instead.

The plan (default: sit 120 s, walk 120 s, run 120 s) gives the true activity of every
1.5 s window. Windows within --skip seconds of the start or of a change are left out,
because the person is still changing activity. Only windows in which the watch actually
used the thigh unit (model = fused) are scored, so all three errors are on the same windows;
the share of windows with fusion active is reported too.

Threshold (fixed before testing, REQ-AC-02 and REQ-AC-09):
  fused error <= 15 % in every run (REQ-AC-02); fusion stays the primary design only if the
  mean fused error is lower than the mean wrist-only error (REQ-AC-09, proposal R3 rule).

Usage:
  python score_gate2_runs.py S0021.csv S0022.csv S0023.csv S0024.csv S0025.csv
  python score_gate2_runs.py runs/*.csv --plan sedentary:120,walking:120,running:120 --out gate2
Writes <out>_runs.csv, <out>_summary.txt, <out>_table.tex (rows for the paper) and
<out>_figure.png (+ .pdf).
"""
import argparse
import csv
import math
import os
import statistics as st
import sys

WIN_S = 1.5
STAND_DEG = 45.0      # thigh tilt below this = standing (stand-up detection for alignment)
THRESHOLD = 15.0


def parse_plan(text):
    plan, t = [], 0.0
    for part in text.split(","):
        name, dur = part.split(":")
        plan.append((t, t + float(dur), name.strip()))
        t += float(dur)
    return plan


def truth_at(t, plan, skip, end_skip):
    """True label of a window ending at time t (s), or None if it must be skipped."""
    start = t - WIN_S
    for a, b, name in plan:
        if start >= a + skip and t <= b - end_skip:
            return name
    return None


def score_file(path, plan, skip, align=True, end_skip=5.0):
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise SystemExit(f"{path}: empty file")
    ms0 = float(rows[0]["ms"]) - WIN_S * 1000      # first window ends 1.5 s after the start
    offset = 0.0
    if align:
        # Time 0 of the plan = the moment the wearer stood up (end of the sitting phase), found
        # from the thigh tilt alone (sitting ~75-90 deg, standing ~0-20 deg), not from any
        # classifier output. The planned stand-up time is the end of the first phase.
        stand_t = None
        for r in rows:
            t = (float(r["ms"]) - ms0) / 1000.0
            tilt = r.get("t_tilt_mean") or ""
            if t > 30 and tilt and float(tilt) < STAND_DEG:
                stand_t = t - WIN_S / 2            # midpoint of the first standing window
                break
        if stand_t is None:
            raise SystemExit(f"{path}: no stand-up found in the thigh tilt (needs a sitting phase first)")
        offset = stand_t - plan[0][1]
    total = fused_rows = 0
    n = {"wrist": 0, "thigh": 0, "fused": 0}
    wrong = {"wrist": 0, "thigh": 0, "fused": 0}
    i2c = 0
    seqs = []
    for r in rows:
        t = (float(r["ms"]) - ms0) / 1000.0 - offset
        truth = truth_at(t, plan, skip, end_skip)
        if truth is None:
            continue
        total += 1
        if r["model"] != "fused" or not r["label_thigh"]:
            continue
        fused_rows += 1
        for key, col in (("wrist", "label_wrist"), ("thigh", "label_thigh"), ("fused", "label_raw")):
            n[key] += 1
            wrong[key] += r[col] != truth
        if r.get("thigh_i2c_err"):
            i2c += int(float(r["thigh_i2c_err"]))
        if r.get("thigh_seq"):
            seqs.append(int(float(r["thigh_seq"])))
    if fused_rows == 0:
        raise SystemExit(f"{path}: no scored window had the thigh unit in use (model = fused)")
    err = {k: 100.0 * wrong[k] / n[k] for k in n}
    return {
        "run": os.path.basename(path),
        "start_offset_s": offset,
        "windows_in_plan": total,
        "windows_scored": fused_rows,
        "fusion_active_pct": 100.0 * fused_rows / total,
        "wrist_err_pct": err["wrist"],
        "thigh_err_pct": err["thigh"],
        "fused_err_pct": err["fused"],
        "fused_minus_wrist_pct": err["fused"] - err["wrist"],
        "thigh_i2c_errors": i2c,
    }


def mean_sd(xs):
    return st.mean(xs), (st.stdev(xs) if len(xs) > 1 else float("nan"))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("files", nargs="+")
    p.add_argument("--plan", default="sedentary:120,walking:120,running:120")
    p.add_argument("--skip", type=float, default=10.0, help="seconds left out after the start and each change")
    p.add_argument("--end-skip", type=float, default=5.0,
                   help="seconds left out before each planned change (the wearer's timing is not exact)")
    p.add_argument("--out", default="gate2")
    p.add_argument("--no-align", action="store_true",
                   help="use the file start as time 0 instead of the stand-up seen in the thigh tilt")
    a = p.parse_args()
    plan = parse_plan(a.plan)
    runs = [score_file(f, plan, a.skip, not a.no_align, a.end_skip) for f in a.files]

    with open(a.out + "_runs.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(runs[0].keys()), lineterminator="\n")
        w.writeheader()
        for r in runs:
            w.writerow({k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()})

    fe = [r["fused_err_pct"] for r in runs]
    we = [r["wrist_err_pct"] for r in runs]
    te = [r["thigh_err_pct"] for r in runs]
    d = [r["fused_minus_wrist_pct"] for r in runs]
    fm, fs = mean_sd(fe); wm, ws = mean_sd(we); tm, ts = mean_sd(te); dm, ds = mean_sd(d)
    worst = max(fe)
    margin_mean = (THRESHOLD - fm) / THRESHOLD * 100      # "at most" threshold: positive = inside
    margin_worst = (THRESHOLD - worst) / THRESHOLD * 100
    pass1 = all(x <= THRESHOLD for x in fe)
    pass2 = fm < wm
    lines = [
        f"Gate 2 PoC scoring, {len(runs)} runs, plan {a.plan}, skip {a.skip:g} s after and {a.end_skip:g} s before each change",
        "",
        f"{'run':<14}{'start+s':>8}{'scored':>8}{'fusion%':>9}{'wrist%':>9}{'thigh%':>9}{'fused%':>9}{'f-w':>8}{'i2c':>5}",
    ]
    for r in runs:
        lines.append(f"{r['run']:<14}{r['start_offset_s']:>8.1f}{r['windows_scored']:>8}{r['fusion_active_pct']:>9.1f}{r['wrist_err_pct']:>9.1f}"
                     f"{r['thigh_err_pct']:>9.1f}{r['fused_err_pct']:>9.1f}{r['fused_minus_wrist_pct']:>8.1f}{r['thigh_i2c_errors']:>5}")
    lines += [
        "",
        f"wrist error  mean {wm:.1f} % +- {ws:.1f} %",
        f"thigh error  mean {tm:.1f} % +- {ts:.1f} %",
        f"fused error  mean {fm:.1f} % +- {fs:.1f} %   (worst run {worst:.1f} %)",
        f"fused - wrist mean {dm:+.1f} % +- {ds:.1f} %",
        "",
        f"Criterion 1 (REQ-AC-02): fused error <= {THRESHOLD:g} % in every run: {'PASS' if pass1 else 'FAIL'}",
        f"  margin from the mean {margin_mean:+.0f} %, from the worst run {margin_worst:+.0f} %  [m = (15 - x) / 15 x 100 %]",
        f"Criterion 2 (REQ-AC-09): mean fused error < mean wrist error: {'PASS' if pass2 else 'FAIL'}"
        f" (fused lower in {sum(x < y for x, y in zip(fe, we))} of {len(runs)} runs)",
    ]
    tex = ["% generated by score_gate2_runs.py: paste into the Results table", "\\midrule" if False else ""]
    for i, r in enumerate(runs, 1):
        tex.append(f"{i} ({r['run'].split('.')[0]}) & {r['wrist_err_pct']:.1f} & {r['thigh_err_pct']:.1f} & "
                   f"{r['fused_err_pct']:.1f} & ${r['fused_minus_wrist_pct']:+.1f}$ \\\\")
    tex += ["\\midrule",
            f"$\\bar{{x}} \\pm s$ & ${wm:.1f} \\pm {ws:.1f}$ & ${tm:.1f} \\pm {ts:.1f}$ & ${fm:.1f} \\pm {fs:.1f}$ & ${dm:+.1f} \\pm {ds:.1f}$ \\\\",
            f"Worst run & {max(we):.1f} & {max(te):.1f} & {worst:.1f} & -- \\\\",
            f"Margin, mean & {(THRESHOLD-wm)/THRESHOLD*100:.0f}\\,\\% & {(THRESHOLD-tm)/THRESHOLD*100:.0f}\\,\\% & {margin_mean:.0f}\\,\\% & -- \\\\",
            f"Margin, worst & {(THRESHOLD-max(we))/THRESHOLD*100:.0f}\\,\\% & {(THRESHOLD-max(te))/THRESHOLD*100:.0f}\\,\\% & {margin_worst:.0f}\\,\\% & -- \\\\"]
    open(a.out + "_table.tex", "w").write("\n".join(t for t in tex if t) + "\n")
    text = "\n".join(lines)
    print(text)
    open(a.out + "_summary.txt", "w").write(text + "\n")

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed: no figure")
        return
    fig, ax = plt.subplots(figsize=(3.5, 2.4))
    x = range(1, len(runs) + 1)
    ax.plot(x, we, "s--", color="0.55", label="Wrist only", ms=4, lw=1)
    ax.plot(x, te, "^:", color="0.35", label="Thigh only", ms=4, lw=1)
    ax.plot(x, fe, "o-", color="black", label="Fused", ms=4.5, lw=1.4)
    ax.axhline(THRESHOLD, color="black", lw=0.9, ls="-.")
    ax.text(len(runs) + 0.35, THRESHOLD, "15 % threshold", va="bottom", ha="right", fontsize=7)
    ax.set_xticks(list(x)); ax.set_xlabel("Run"); ax.set_ylabel("Window error (%)")
    ax.set_ylim(0, max(THRESHOLD * 1.25, max(we + te + fe) * 1.15))
    ax.legend(fontsize=7, frameon=False, loc="upper left", ncol=3)
    ax.tick_params(labelsize=7); ax.xaxis.label.set_size(8); ax.yaxis.label.set_size(8)
    fig.tight_layout(pad=0.3)
    fig.savefig(a.out + "_figure.png", dpi=300); fig.savefig(a.out + "_figure.pdf")
    print(f"\nwrote {a.out}_runs.csv, {a.out}_summary.txt, {a.out}_figure.png/.pdf")


if __name__ == "__main__":
    sys.exit(main())
