import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import hashlib
from itertools import product
import json
from pathlib import Path
import random
from statistics import fmean

from sim.model import CONFIG, POLICIES, run

ROOT = Path(__file__).resolve().parents[1]
MODEL_SPEC = "sim-v0.6"
SEEDS = tuple(range(11, 31))
RIDERS = (10, 14, 18, 22, 24, 26, 30)
DISPATCH = ("self", "system", "reroute")
RAIN = dict(rain=1, demand_uplift=0.3)
SCENARIOS = {
    "rain": RAIN, "dry": {}, "wet": dict(rain=1),
    "low": dict(base_rate=0.45), "low_rain": dict(base_rate=0.45, rain=1),
    "tail": dict(RAIN, prep_sigma=0.8), "cancel": dict(RAIN, patience=20),
}


def mean(values):
    values = [x for x in values if x is not None]
    return fmean(values) if values else None


def measure(baseline, treatment, cfg):
    base, old_riders = baseline
    treated, riders = treatment
    common, apps, others, buyers = [], [], [], []
    for a, b in zip(base, treated, strict=True):
        assert (a.oid, a.t_arrive, a.home, a.shop, a.ready, a.applicant) == (
            b.oid, b.t_arrive, b.home, b.shop, b.ready, b.applicant)
        assert not b.sold or b.applicant
        if a.cancelled or b.cancelled:
            continue
        gain = a.delivered - b.delivered
        common.append(gain)
        (apps if b.applicant else others).append(gain)
        if b.sold:
            buyers.append(gain)
    sold = [o for o in treated if o.sold]
    failed = sum(o.cancelled or o.delivered > o.promise for o in sold)
    fees = len(sold) * cfg["fee"]
    refunds = failed * cfg["fee"]
    comp = failed * cfg["comp"]
    share = fees * cfg["rider_share"]
    cash = fees - refunds - comp - share
    km = sum(r.km for r in riders) - sum(r.km for r in old_riders)
    wait = sum(r.wait_min for r in riders) - sum(r.wait_min for r in old_riders)
    old_times = [o.delivered - o.t_arrive for o in base if not o.cancelled]
    times = [o.delivered - o.t_arrive for o in treated if not o.cancelled]
    def loss_gain(penalty):
        return (sum(old_times) - sum(times) + penalty * (len(times) - len(old_times))) / len(base)
    return dict(orders=len(base), applicants=sum(o.applicant for o in base), sold=len(sold),
                paired=len(common), paired_app=len(apps), paired_sold=len(buyers),
                hits=sum(g >= cfg["claim"] for g in buyers),
                faster=sum(g > 1e-8 for g in buyers), app=mean(apps), other=mean(others),
                all=mean(common), buyer=mean(buyers), km=km, wait=wait,
                fees=fees, refunds=refunds, comp=comp, share=share, cash=cash,
                after_km=cash - cfg["cost_per_km"] * km, base_cancel=len(base)-len(old_times),
                cancel=len(base)-len(times), loss30=loss_gain(30), loss120=loss_gain(120),
                max_time=max(times, default=None), base_time=mean(old_times), time=mean(times))


def batch(key):
    scenario, riders, dispatch, seed = key
    cfg = dict(CONFIG, n_riders=riders, dispatch=dispatch, **SCENARIOS[scenario])
    base = run("normal", cfg, seed)
    return [dict(scenario=scenario, riders=riders, dispatch=dispatch, policy=p, seed=seed,
                 **measure(base, run(p, cfg, seed), cfg)) for p in POLICIES[1:]]


def interval(rows, draws):
    values = [r["app"] for r in rows]
    if None in values:
        return None, None
    means = sorted(sum(values[i] for i in sample) / len(values) for sample in draws)
    return means[len(means)//40], means[39*len(means)//40]


def clean(row):
    return {k: round(v, 6) if isinstance(v, float) else v for k, v in row.items()}


def summarize(rows):
    groups = {}
    ids = ("scenario", "riders", "dispatch", "policy")
    for row in rows:
        groups.setdefault(tuple(row[i] for i in ids), []).append(row)
    rng = random.Random(20261124)
    draws = [[rng.randrange(len(SEEDS)) for _ in SEEDS] for _ in range(10000)]
    results = []
    for key, group in groups.items():
        assert [g["seed"] for g in group] == list(SEEDS)
        summary = dict(zip(ids, key), seeds=len(group))
        for col in group[0]:
            if col not in ids and col != "seed":
                summary[col] = mean(g[col] for g in group)
        summary["lo"], summary["hi"] = interval(group, draws)
        summary["buyer_batches"] = sum(r["buyer"] is not None for r in group)
        paired = sum(r["paired_sold"] for r in group)
        summary["hit"] = sum(r["hits"] for r in group)/paired if paired else None
        summary["max_time"] = max(r["max_time"] for r in group if r["max_time"] is not None)
        results.append(clean(summary))
    return results


def write_table(path, rows):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main(jobs):
    keys = list(product(SCENARIOS, RIDERS, DISPATCH, SEEDS))
    rows = []
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for i, group in enumerate(pool.map(batch, keys), 1):
            rows.extend(group)
            if i % 210 == 0:
                print(f"R39 {i}/{len(keys)}", flush=True)
    summary = summarize(rows)
    write_table(ROOT / "results/frontier.csv", [clean(row) for row in rows])
    write_table(ROOT / "results/summary.csv", summary)
    data = json.dumps(summary, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    (ROOT / "website/data.js").write_text("window.FRONTIER=" + data + ";\n", encoding="utf-8", newline="\n")
    digest = hashlib.sha256()
    for name in ("model.py", "run.py"):
        digest.update(name.encode())
        digest.update(Path(__file__).with_name(name).read_text(encoding="utf-8").encode())
    record = dict(model_spec=MODEL_SPEC, code_sha256=digest.hexdigest(), seeds=SEEDS,
                  config=CONFIG, scenarios=SCENARIOS, riders=RIDERS, dispatch=DISPATCH, policies=POLICIES)
    (ROOT / "results/design.json").write_text(json.dumps(record, indent=2)+"\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--jobs", type=int, default=4)
    main(parser.parse_args().jobs)
