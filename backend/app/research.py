import argparse
import csv
import json
import random
from datetime import date, timedelta
from io import StringIO
from math import ceil
from pathlib import Path
from statistics import median
from time import perf_counter
from types import SimpleNamespace

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from sqlalchemy import select

from . import audit, ocr, rules
from .allocation import Demand, Supply, optimize
from .db import ROOT, now, record, serialize_writes
from .models import Experiment, ResearchResult, Role
from .security import Actor, Db, require
from .views import Paging, find, page

router = APIRouter()
CLOCK = date(2026, 1, 15)
SEED = 2616
CONFIG = SimpleNamespace(
    id=1, min_days=14, transit_days=2, critical_days=7, soon_days=30, monitor_days=90, require_seal=True
)
STRATEGIES = ("FIFO", "EEFO", "MEDISHARE")


def timed(fn, *args):
    start = perf_counter()
    result = fn(*args)
    return result, (perf_counter() - start) * 1000


def allocation_bench():
    rng = random.Random(SEED)
    raw = []
    for i in range(20):
        n = 10 if i < 16 else 60
        stock = [Supply(j, rng.randint(5, 100), rng.randint(-2, 180), f"{j:04}") for j in range(n)]
        demand = [
            Demand(j, rng.randint(5, 160), rng.randint(1, 3), rng.randint(1, 40)) for j in range(n * 2 // 3)
        ]
        minimums = {r.id: rng.randint(7, 140) for r in demand}
        eligible = {
            (s.id, r.id)
            for s in stock
            for r in demand
            if s.id % 3 == r.id % 3
            and r.due >= CONFIG.transit_days
            and s.id % 11 != 10
            and s.days >= max(CONFIG.min_days, CONFIG.transit_days + minimums[r.id])
        }
        feasible_demand = {r for _, r in eligible}
        for strategy in STRATEGIES:
            lines, milliseconds = timed(optimize, strategy, stock, demand, eligible)
            eligible_demand = sum(r.quantity for r in demand if r.id in feasible_demand)
            quantities = sum(q for _, _, q in lines)
            raw.append(
                {
                    "scenario": i + 1,
                    "strategy": strategy,
                    "eligible_demand": eligible_demand,
                    "allocated": quantities,
                    "unfulfilled": eligible_demand - quantities,
                    "allocations": len(lines),
                    "fragmentation": len(lines) - len({r for _, r, _ in lines}),
                    "eligibility_violations": sum((s, r) not in eligible for s, r, _ in lines),
                    "projected_expiry_failures": sum(
                        stock[s].days < CONFIG.transit_days + minimums[r] for s, r, _ in lines
                    ),
                    "milliseconds": round(milliseconds, 5),
                }
            )
    groups = {}
    for strategy in STRATEGIES:
        rows = [row for row in raw if row["strategy"] == strategy]
        sums = {
            key: sum(row[key] for row in rows)
            for key in (
                "eligible_demand",
                "allocated",
                "unfulfilled",
                "allocations",
                "fragmentation",
                "eligibility_violations",
                "projected_expiry_failures",
            )
        }
        groups[strategy] = {
            **sums,
            "fulfillment_pct": round(100 * sums["allocated"] / max(1, sums["eligible_demand"]), 2),
            "mean_ms": round(sum(row["milliseconds"] for row in rows) / len(rows), 5),
        }
    return 20, groups, raw, "Synthetic demand and stock graphs. Time measurements depend on the host."


def eligibility_bench():
    cases = [
        ("verified", {}, "VERIFIED", rules.PASS, "MONITOR"),
        ("expired", {"expiry": CLOCK - timedelta(days=1)}, "VERIFIED", rules.FAIL, "EXPIRED"),
        ("missing expiry", {"expiry": None}, "VERIFIED", rules.HOLD, "UNKNOWN"),
        ("ambiguous", {"expiry_precision": "UNKNOWN"}, "VERIFIED", rules.HOLD, "UNKNOWN"),
        ("unverified storage", {"storage": "UNKNOWN"}, "VERIFIED", rules.HOLD, "MONITOR"),
        ("damaged", {"package": "DAMAGED"}, "VERIFIED", rules.FAIL, "MONITOR"),
        ("unknown recall", {"recall": "UNKNOWN"}, "VERIFIED", rules.HOLD, "MONITOR"),
        ("recalled", {"recall": "RECALLED"}, "VERIFIED", rules.FAIL, "MONITOR"),
        ("unverified donor", {}, "PENDING", rules.HOLD, "MONITOR"),
        ("near expiry", {"expiry": CLOCK + timedelta(days=8)}, "VERIFIED", rules.FAIL, "EXPIRING_SOON"),
        ("expires today", {"expiry": CLOCK}, "VERIFIED", rules.FAIL, "CRITICAL"),
        ("exact minimum", {"expiry": CLOCK + timedelta(days=14)}, "VERIFIED", rules.PASS, "EXPIRING_SOON"),
        ("healthy", {"expiry": CLOCK + timedelta(days=91)}, "VERIFIED", rules.PASS, "HEALTHY"),
        (
            "explicit failure with missing evidence",
            {"package": "DAMAGED", "recall": "UNKNOWN"},
            "VERIFIED",
            rules.FAIL,
            "MONITOR",
        ),
    ]
    rows = []
    for name, overrides, donor, expected, expected_band in cases:
        batch = rules.fixture(CLOCK)
        vars(batch).update(overrides)
        actual = rules.evaluate(batch, donor, CONFIG, CLOCK)["status"]
        band, _ = rules.band(
            batch.expiry, batch.status == "VERIFIED" and batch.expiry_precision != "UNKNOWN", CLOCK, CONFIG
        )
        rows.append(
            {
                "scenario": name,
                "expected": expected,
                "actual": actual,
                "expected_band": expected_band,
                "actual_band": band,
            }
        )
    metrics = {"correct": sum(r["expected"] == r["actual"] for r in rows)}
    metrics["accuracy_pct"] = round(100 * metrics["correct"] / len(rows), 2)
    for state, key in (
        (rules.PASS, "false_pass"),
        (rules.FAIL, "false_fail"),
        (rules.HOLD, "incorrect_hold"),
    ):
        metrics[key] = sum(r["expected"] != state and r["actual"] == state for r in rows)
    metrics["ineligible_gate_blocks"] = sum(
        r["expected"] != rules.PASS and r["actual"] != rules.PASS for r in rows
    )
    alert = {"EXPIRED", "CRITICAL", "EXPIRING_SOON"}
    tp = sum(r["expected_band"] in alert and r["actual_band"] in alert for r in rows)
    precision = tp / max(1, sum(r["actual_band"] in alert for r in rows))
    recall = tp / max(1, sum(r["expected_band"] in alert for r in rows))
    metrics.update(
        precision=precision, recall=recall, f1=2 * precision * recall / max(1e-10, precision + recall)
    )
    return (
        len(rows),
        metrics,
        rows,
        "Manually specified synthetic boundary cases. Gate blocks measure rule output, while transactional attempts are covered by integration tests.",
    )


def audit_bench():
    from fastapi.testclient import TestClient

    from .main import app

    records, plain = [], []
    append_ms, plain_ms = 0.0, 0.0
    previous = audit.GENESIS
    for i in range(1, 501):
        event = {
            "id": i,
            "previous": previous,
            "actor_id": 1,
            "role": "VERIFIER",
            "org_id": None,
            "event": "SYNTHETIC",
            "entity": "transfer",
            "entity_id": i,
            "timestamp": CLOCK.isoformat(),
            "payload": {"quantity": i},
            "schema_version": 1,
        }
        _, milliseconds = timed(plain.append, event.copy())
        plain_ms += milliseconds
        start = perf_counter()
        event["digest"] = previous = audit.digest(event)
        records.append(event)
        append_ms += (perf_counter() - start) * 1000
    clean, verify_ms = timed(audit.verify, records)
    raw = []
    for idx in range(0, 500, 25):
        modified = records.copy()
        modified[idx] = {**modified[idx], "payload": {"quantity": 0}}
        outcome = audit.verify(modified)
        raw.append({"sequence": idx + 1, "detected": not outcome["valid"]})
    metrics = {
        "events": len(records),
        "verified": clean["valid"],
        "tamper_detection_pct": 100 * sum(r["detected"] for r in raw) / len(raw),
        "hash_append_total_ms": round(append_ms, 5),
        "plain_append_total_ms": round(plain_ms, 5),
        "verify_ms": round(verify_ms, 5),
    }
    timings = []
    failures = 0
    with TestClient(app) as client:
        client.get("/health")
        api_start = perf_counter()
        for sample in range(100):
            response, milliseconds = timed(client.get, "/health")
            ok = response.status_code == 200 and response.json() == {"status": "ok"}
            timings.append(milliseconds)
            failures += not ok
            raw.append(
                {
                    "sample": sample + 1,
                    "endpoint": "/health",
                    "status": response.status_code,
                    "api_ms": round(milliseconds, 5),
                }
            )
        elapsed = perf_counter() - api_start
    metrics.update(
        api_samples=len(timings),
        api_median_ms=round(median(timings), 5),
        api_p95_ms=round(sorted(timings)[ceil(0.95 * len(timings)) - 1], 5),
        api_requests_per_second=round(len(timings) / elapsed, 2),
        api_failure_pct=round(100 * failures / len(timings), 2),
    )
    limitation = (
        "Hash and plain append timings use isolated in-memory records. API timings cover serial, "
        "in-process liveness requests through ASGI without network or database latency."
    )
    return len(records), metrics, raw, limitation


LABELS = (
    ("Aster Demo", "AT2601", "2027-06-30", "2027-06-30", 0, 0),
    ("Luma Demo", "LM2602", "JUL 2027", "2027-07-31", -1.1, 0),
    ("Cedar Demo", "CD2603", "08/27", "2027-08-31", 1.2, 0.8),
    ("Harbor Demo", "HB2604", "28/09/2027", "2027-09-28", 0, 1.1),
    ("Juniper Demo", "JN2605", "03/04/2027", None, 1.8, 0.5),
    ("Vale Demo", "VL2606", "2027-10-31", "2027-10-31", 0, 2.5),
)


def fixture_labels(directory):
    directory.mkdir(parents=True, exist_ok=True)
    cases = []
    for index, (name, batch, printed, expiry, rotation, blur) in enumerate(LABELS, 1):
        image = Image.new("RGB", (1100, 420), "#fdfcf6")
        draw = ImageDraw.Draw(image)
        font = (
            ImageFont.truetype("DejaVuSans.ttf", 43)
            if Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf").exists()
            else ImageFont.load_default(size=46)
        )
        text = (
            f"MEDICINE: {name}\nBATCH: {batch}\nMFG: 2026-01-15\nEXP: {printed}\nMANUFACTURER: Fictional Lab"
        )
        draw.multiline_text((60, 50), text, font=font, fill="#1c2528", spacing=14)
        if rotation:
            image = image.rotate(rotation, fillcolor="#fdfcf6")
        if blur:
            image = image.filter(ImageFilter.GaussianBlur(blur))
        path = directory / f"label-{index:02}.png"
        image.save(path)
        cases.append(
            {
                "file": path.name,
                "name": name,
                "batch": batch,
                "expiry": expiry,
                "printed": printed,
                "text": text,
            }
        )
    (directory / "annotations.json").write_text(json.dumps(cases, indent=2), encoding="utf-8")
    return cases


def edit_distance(left, right):
    previous = list(range(len(right) + 1))
    for i, item in enumerate(left, 1):
        current = [i]
        for j, other in enumerate(right, 1):
            current.append(min(current[-1] + 1, previous[j] + 1, previous[j - 1] + (item != other)))
        previous = current
    return previous[-1]


def ocr_bench():
    directory = ROOT / "research" / "fixtures"
    cases = (
        json.loads((directory / "annotations.json").read_text("utf-8"))
        if (directory / "annotations.json").exists()
        else fixture_labels(directory)
    )
    rows = []
    for case in cases:
        result = ocr.scan(ocr.decode((directory / case["file"]).read_bytes()))
        observed = {field: result["fields"][field]["value"] for field in ("name", "batch", "expiry")}
        expected = {field: case[field] for field in observed}
        printed = result["fields"]["expiry"]["raw"]
        normalized_raw = " ".join(result["raw"].split())
        reference = " ".join(case["text"].split())
        rows.append(
            {
                "file": case["file"],
                "expected": expected,
                "observed": observed,
                "raw": result["raw"],
                "parsed_printed": printed,
                "printed_matches": printed == case["printed"],
                "correction_required": expected != observed
                or printed != case["printed"]
                or any(result["fields"][f]["state"] != "CONFIRM" for f in expected),
                "cer": edit_distance(reference, normalized_raw) / len(reference),
                "wer": edit_distance(reference.split(), normalized_raw.split()) / len(reference.split()),
                "milliseconds": result["milliseconds"],
                "parser_correct": ocr.normalize_date(case["printed"])[0] == case["expiry"],
            }
        )
    n = len(rows)
    metrics = {
        f"{f}_exact_count": sum(
            row["expected"][f] == row["observed"][f] and (f != "expiry" or row["printed_matches"])
            for row in rows
        )
        for f in ("name", "batch", "expiry")
    }
    metrics.update(
        {
            f"{f}_exact_pct": round(100 * metrics[f"{f}_exact_count"] / n, 2)
            for f in ("name", "batch", "expiry")
        }
    )
    metrics.update(
        parser_accuracy_pct=round(100 * sum(r["parser_correct"] for r in rows) / n, 2),
        corrections_pct=round(100 * sum(r["correction_required"] for r in rows) / n, 2),
        cer=round(sum(r["cer"] for r in rows) / n, 4),
        wer=round(sum(r["wer"] for r in rows) / n, 4),
        mean_ms=round(sum(r["milliseconds"] for r in rows) / n, 2),
    )
    return (
        n,
        metrics,
        rows,
        "Generated English label images with explicit ground truth. Review remains mandatory for every critical field.",
    )


RUNNERS = {
    "allocation": allocation_bench,
    "eligibility": eligibility_bench,
    "audit": audit_bench,
    "ocr": ocr_bench,
}


def run(kind):
    start = now()
    n, metrics, raw, limitations = RUNNERS[kind]()
    settings = {**vars(CONFIG), "clock": CLOCK.isoformat()}
    if kind == "ocr":
        settings.update(ocr.versions())
    header = {
        "kind": kind,
        "dataset": f"synthetic-{kind}-v1",
        "dataset_size": n,
        "seed": SEED,
        "version": "1.0",
        "software_version": "0.1.0",
        "configuration": settings,
        "started_at": start,
        "ended_at": now(),
        "limitations": limitations,
    }
    return header, {"metrics": metrics, "raw": raw}


def output_csv(rows):
    fields = list(dict.fromkeys(key for row in rows for key in row))
    buf = StringIO()
    writer = csv.DictWriter(buf, fieldnames=fields)
    writer.writeheader()
    for row in rows:
        writer.writerow({k: json.dumps(v) if isinstance(v, (dict, list)) else v for k, v in row.items()})
    return buf.getvalue()


@router.post("/research/{kind}", status_code=201)
def experiment(kind: str, actor: Actor, db: Db):
    require(actor, Role.ADMIN)
    if kind not in RUNNERS:
        raise HTTPException(404, "Experiment not found.")
    header, result = run(kind)
    serialize_writes(db)
    row = Experiment(**header)
    db.add(row)
    db.flush()
    db.add(ResearchResult(experiment_id=row.id, **result))
    audit.append(
        db, actor, "RESEARCH_EXECUTED", "experiment", row.id, {"kind": kind, "dataset_size": row.dataset_size}
    )
    db.commit()
    return {**record(row), **result}


@router.get("/research/experiments")
def experiments(actor: Actor, db: Db, paging: Paging, kind: str | None = None):
    require(actor, Role.ADMIN)
    query = select(Experiment).order_by(Experiment.id.desc())
    if kind is not None:
        query = query.where(Experiment.kind == kind)
    return page(db, query, paging)


@router.get("/research/experiments/{key}")
def experiment_detail(key: int, actor: Actor, db: Db):
    require(actor, Role.ADMIN)
    row = find(db, Experiment, key)
    result = find(db, ResearchResult, key)
    return {**record(row), "metrics": result.metrics, "raw": result.raw}


@router.get("/research/experiments/{key}/export")
def export(key: int, actor: Actor, db: Db, format: str = "json"):
    result = experiment_detail(key, actor, db)
    if format == "csv":
        return Response(
            output_csv(result["raw"]),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="experiment-{key}.csv"'},
        )
    if format != "json":
        raise HTTPException(422, "Select CSV or JSON.")
    return Response(
        json.dumps(result, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="experiment-{key}.json"'},
    )


def export_local(kind):
    header, results = run(kind)
    directory = ROOT / "research" / "results"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{kind}.json").write_text(
        json.dumps({**header, **results}, indent=2) + "\n", encoding="utf-8"
    )
    (directory / f"{kind}.csv").write_text(output_csv(results["raw"]), encoding="utf-8", newline="")
    print(kind, json.dumps(results["metrics"]))
    if kind == "allocation":
        from matplotlib import pyplot as plt

        chart = ROOT / "research" / "figures"
        chart.mkdir(parents=True, exist_ok=True)
        fig, ax = plt.subplots(figsize=(7.5, 4.3), layout="constrained")
        metrics = results["metrics"]
        bars = ax.bar(
            list(metrics),
            [row["fulfillment_pct"] for row in metrics.values()],
            color=["#7895a6", "#3c8795", "#0f766e"],
        )
        ax.bar_label(bars, fmt="%.2f%%", padding=4)
        ax.set(
            ylim=(0, 106),
            ylabel="Eligible demand fulfilled (%)",
            title="Allocation on 20 synthetic scenarios",
        )
        ax.spines[["top", "right"]].set_visible(False)
        fig.savefig(chart / "allocation.png", dpi=180)
        plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("kind", choices=[*RUNNERS, "all", "fixtures"])
    args = parser.parse_args()
    if args.kind == "fixtures":
        fixture_labels(ROOT / "research" / "fixtures")
    else:
        for kind in RUNNERS if args.kind == "all" else (args.kind,):
            try:
                export_local(kind)
            except HTTPException as error:
                raise SystemExit(error.detail) from None
