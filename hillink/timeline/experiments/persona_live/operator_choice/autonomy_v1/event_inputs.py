"""Public boundary for excluded event-specific inputs."""

ID = "EVENT_INPUTS_NOT_INCLUDED"
SHA = ""
SESSIONS = ()
PACKAGES = {}


def package(_snapshot, _pid):
    return None


def validate(_config, _start, _duration):
    raise ValueError("PUBLIC_EVENT_INPUTS_NOT_INCLUDED")


def validate_visits(snapshot, _visits, _request):
    if snapshot and snapshot.get("event_card_id") not in (None, "NONE"):
        raise ValueError("PUBLIC_EVENT_INPUTS_NOT_INCLUDED")


def source():
    raise ValueError("PUBLIC_EVENT_INPUTS_NOT_INCLUDED")


def actor_package(_actor):
    return None


def breakfast_day(_snapshot):
    return None


def benefit(_actor, _candidate):
    return None


def lounge_reasons(_actor, _product, _time, _duration):
    return None
