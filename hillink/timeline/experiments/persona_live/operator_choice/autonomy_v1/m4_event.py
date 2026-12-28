"""Event-specific runtime inputs are not included in the public release."""

VERSION = "public-no-event-inputs-v1"


def event_memory(_events, _day, _time, _policy):
    raise ValueError("PUBLIC_EVENT_INPUTS_NOT_INCLUDED")


def event_adjustment(_offer, _terms, _memory):
    raise ValueError("PUBLIC_EVENT_INPUTS_NOT_INCLUDED")
