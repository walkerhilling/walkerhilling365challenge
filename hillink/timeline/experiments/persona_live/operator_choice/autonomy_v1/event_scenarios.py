"""Public event-scenario boundary; event-specific inputs are not included."""
from contextlib import contextmanager
from datetime import date, timedelta
import hashlib
from pathlib import Path

VERSION = "public-no-event-inputs-v1"
IDS = ("NONE",)


def snapshot(config, start, duration):
    if not isinstance(config, dict):
        raise ValueError("PUBLIC_EVENT_INPUTS_NOT_INCLUDED")
    if config.get("event_card_id") not in (None, "NONE", "none"):
        raise ValueError("PUBLIC_EVENT_INPUTS_NOT_INCLUDED")
    if config.get("entitlements"):
        raise ValueError("PUBLIC_EVENT_INPUTS_NOT_INCLUDED")
    start_day = date.fromisoformat(start)
    if duration == "day_visit":
        nights = 0
    elif duration == "stay_1":
        nights = 1
    elif duration == "stay_2":
        nights = 2
    elif duration == "stay_3":
        nights = 3
    else:
        raise ValueError("PUBLIC_DURATION_NOT_SUPPORTED")
    return {
        "event_card_id": "NONE",
        "enabled": False,
        "start_date": start,
        "duration": duration,
        "entitlements": {},
        "sources": [],
        "snapshot_sha256": hashlib.sha256(
            f"{VERSION}:{start}:{duration}".encode("utf-8")
        ).hexdigest(),
        "scenario_id": VERSION,
        "source_date_range": [
            start,
            (start_day + timedelta(days=nights)).isoformat(),
        ],
        "weekdays": [],
    }


def active(_scenario, _day):
    return False


def schedule(scenario):
    start = date.fromisoformat(scenario["start_date"])
    end = date.fromisoformat(scenario["source_date_range"][1])
    return [
        {"date": (start + timedelta(days=offset)).isoformat(), "event": False}
        for offset in range((end - start).days + 1)
    ]


def eligibility(_actor, _scenario):
    return []


def contract(_actor, _scenario):
    raise ValueError("PUBLIC_EVENT_INPUTS_NOT_INCLUDED")


@contextmanager
def install(scenario):
    snapshot_value = scenario.get("scenario_snapshot") or {}
    if snapshot_value.get("event_card_id") not in (None, "NONE"):
        raise ValueError("PUBLIC_EVENT_INPUTS_NOT_INCLUDED")
    yield


def run_one(pid, scenario, inputs):
    from . import candidate_services as C
    from . import m4_runtime as M4

    with C.install(scenario["date"]), install(scenario):
        return M4.run_one(pid, scenario, inputs)


def run_many(ids, scenario, inputs):
    from . import candidate_services as C
    from . import m4_runtime as M4

    with C.install(scenario["date"]), install(scenario):
        result = M4.run_many(ids, scenario, inputs)
        snapshot_value = scenario.get("scenario_snapshot") or {}
        result["shared_world"]["scenario_snapshot_sha256"] = snapshot_value.get(
            "snapshot_sha256", ""
        )
        return result


def runtime_signature():
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
