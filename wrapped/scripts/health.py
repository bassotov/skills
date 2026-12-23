#!/usr/bin/env python3
"""Workouts, steps, sleep and heart from an Apple Health export (Health app → your picture → Export All Health Data).

    python3 health.py export.zip --year 2026 --out ~/Wrapped/2026/data/health.json

Reads the file on this computer, a piece at a time, because it can be gigabytes. Writes totals only, never a single reading.
Steps are counted by the phone and the watch at once, so each day takes the one that counted more. A run that both the
watch and an app like Strava wrote down is one run.
"""

from __future__ import annotations

import argparse
import collections
import datetime
import json
import sys
import zipfile
from pathlib import Path
from xml.etree.ElementTree import iterparse

NAMES = {"TraditionalStrengthTraining": "Strength", "FunctionalStrengthTraining": "Strength", "HighIntensityIntervalTraining": "HIIT", "Running": "Runs", "Walking": "Walks", "Cycling": "Rides", "Hiking": "Hikes", "Swimming": "Swims"}
STEPS, DISTANCE, PULSE, SLEEP = (
    "HKQuantityTypeIdentifierStepCount", "HKQuantityTypeIdentifierDistanceWalkingRunning", "HKQuantityTypeIdentifierRestingHeartRate", "HKCategoryTypeIdentifierSleepAnalysis",
)
KM = {"km": 1, "mi": 1.609344, "m": 0.001}


def spaced(name: str) -> str:
    return NAMES.get(name) or "".join(f" {c.lower()}" if c.isupper() and i else c for i, c in enumerate(name))


def moment(text: str) -> datetime.datetime:
    return datetime.datetime.strptime(text[:19], "%Y-%m-%d %H:%M:%S")


def main():
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("file", type=Path)
    ask.add_argument("--year", type=int, default=datetime.date.today().year)
    ask.add_argument("--out", type=Path)
    options = ask.parse_args()
    file = options.file.expanduser()
    if file.suffix == ".zip":
        bundle = zipfile.ZipFile(file)
        # The name of the file is in the language of the phone.
        inside = [i for i in bundle.infolist() if i.filename.endswith(".xml") and "cda" not in i.filename.lower()]
        if not inside:
            sys.exit("There is no export in that zip")
        stream = bundle.open(max(inside, key=lambda i: i.file_size))
    else:
        stream = file.open("rb")

    year = str(options.year)
    done = []
    by_source = {STEPS: collections.defaultdict(collections.Counter), DISTANCE: collections.defaultdict(collections.Counter)}
    pulse, sleep = collections.defaultdict(list), collections.defaultdict(list)
    root = None
    for event, node in iterparse(stream, events=("start", "end")):
        if root is None:
            root = node
        if event != "end" or node.tag not in ("Record", "Workout"):
            continue
        start = node.get("startDate", "")
        kind = node.get("type")
        if node.tag == "Workout" and start.startswith(year):
            kind = spaced(node.get("workoutActivityType", "").replace("HKWorkoutActivityType", ""))
            done.append((kind, moment(start), moment(node.get("endDate") or start), node.get("sourceName")))
        elif kind in by_source and start.startswith(year):
            by_source[kind][start[:10]][node.get("sourceName")] += float(node.get("value", 0)) * KM.get(node.get("unit"), 1)
        elif kind == PULSE and start.startswith(year):
            pulse[int(start[5:7]) - 1].append(float(node.get("value", 0)))
        elif kind == SLEEP and "Asleep" in node.get("value", "") and node.get("endDate", "").startswith(year):
            # A night belongs to the morning it ends on.
            sleep[(moment(start) + datetime.timedelta(hours=6)).date().isoformat()].append((moment(start), moment(node.get("endDate"))))
        # Or all of it stays in memory.
        root.clear()

    workouts = collections.defaultdict(lambda: [0] * 12)
    workout_days = collections.Counter()
    kept, twice = [], 0
    for kind, start, end, source in sorted(done, key=lambda workout: workout[:3]):
        # Half of the shorter one, so two sets in a row stay two.
        if any(k == kind and s != source and (min(end, b) - max(start, a)) * 2 > min(end - start, b - a) for k, a, b, s in kept[-4:]):
            twice += 1
            continue
        kept.append((kind, start, end, source))
        workouts[kind][start.month - 1] += 1
        workout_days[start.date().isoformat()] += 1
    if twice:
        print(f"note: {twice} workouts were written down by two apps and count once")

    def per_day(kind, digits=0):
        days = {day: round(max(sources.values()), digits or None) for day, sources in sorted(by_source[kind].items())}
        return days, [round(sum(v for d, v in days.items() if int(d[5:7]) == m), digits or None) for m in range(1, 13)]

    def slept(parts) -> float:
        """Hours, with what two devices both saw counted once."""
        total, end = 0.0, datetime.datetime.min
        for start, stop in sorted(parts):
            total += max(0.0, (stop - max(start, end)).total_seconds())
            end = max(end, stop)
        return total / 3600

    steps, step_months = per_day(STEPS)
    distance, distance_months = per_day(DISTANCE, 1)
    nights = [hours for parts in sleep.values() if (hours := slept(parts)) > 2]
    average = lambda values, digits=None: round(sum(values) / len(values), digits) if values else None
    kinds = [{"name": name, "months": months} for name, months in sorted(workouts.items(), key=lambda kind: -sum(kind[1]))]
    if len(kinds) > 6:
        first = [kind for kind in kinds if kind["name"] != "Other"][:5]
        rest = [sum(kind["months"][m] for kind in kinds if kind not in first) for m in range(12)]
        kinds = [*first, {"name": "Other", "months": rest}]
    result = {
        "source": f"Apple Health, exported {datetime.date.fromtimestamp(file.stat().st_mtime)}",
        "kinds": kinds,
        "days": dict(sorted(workout_days.items())),
        "dates": sorted(workout_days),
        "workouts": sum(workout_days.values()),
        "steps": {"total": sum(steps.values()), "a_day": average(list(steps.values())), "best": max(steps.items(), key=lambda day: day[1], default=None), "months": step_months},
        "walked_km": {"total": round(sum(distance.values())), "months": distance_months},
        "resting_pulse": [average(pulse[m]) for m in range(12)],
        "sleep_hours": average(nights, 2),
    }
    if not (kinds or steps or nights):
        sys.exit(f"Nothing from {year} in there")
    for name, value in result.items():
        if name == "kinds":
            for kind in value:
                print(f"  {sum(kind['months']):>5}  {kind['name']}  {kind['months']}")
        elif name not in ("days", "dates"):
            print(f"{name}: {json.dumps(value, ensure_ascii=False)}")
    if options.out:
        out = options.out.expanduser()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False))
        print(f"{out}. In a tile: \"kinds\", \"days\" or \"dates\": \"data/{out.name}\". The rest is small enough to copy")


if __name__ == "__main__":
    main()
