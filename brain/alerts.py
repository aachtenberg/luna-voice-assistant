"""Spoken alerts: Alertmanager posts an alert to the brain and Luna says it.

Alertmanager can call a webhook but cannot publish MQTT, and the voice service
only listens to MQTT. This module is the piece between them.

It publishes to the timer topic. The voice service already chimes and repeats
whatever message arrives there, so nothing on the voice host has to change for
Luna to speak an alert, and the Stop button cuts an alert the way it cuts a
timer.

What she says is the alert's `spoken` annotation, a sentence written for the
ear ("The hot tub is cold"). Without one she reads `summary`, which is written
for the eye and may sound odd ("33C for 30m"). Only firing alerts are spoken:
a resolved one is dropped.
"""

import json
import re

# The voice service announces every message on this topic (voice/config.py,
# TIMER_TOPIC). Same value as tools/timers.py; not imported from there because
# that module loads the saved timers from disk when it is imported.
ANNOUNCE_TOPIC = "voice-assistant/timer"

# Each line is played three times with chimes, about half a minute in all. An
# alert storm must not turn into ten minutes of speech, so one webhook call
# speaks at most this many alerts and the rest are only counted.
MAX_SPOKEN_PER_POST = 3

# A `summary` can run long, and the line is repeated three times.
MAX_LINE_CHARS = 240


def _alert_name_as_words(name: str) -> str:
    """HotTubTemperatureLow -> "Hot Tub Temperature Low"."""
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name)


def _line_for(alert: dict) -> str:
    annotations = alert.get("annotations") or {}
    labels = alert.get("labels") or {}
    line = annotations.get("spoken") or annotations.get("summary")
    if not line:
        line = "Alert: " + _alert_name_as_words(labels.get("alertname") or "unknown")
    line = re.sub(r"\s+", " ", str(line)).strip()
    if len(line) > MAX_LINE_CHARS:
        line = line[:MAX_LINE_CHARS].rsplit(" ", 1)[0]
    return line


def spoken_lines(payload: dict) -> tuple[list[str], int]:
    """What Luna should say for one Alertmanager webhook call.

    Returns the lines to speak and how many firing alerts were left out
    because the call carried more than MAX_SPOKEN_PER_POST.
    """
    lines = []
    for alert in payload.get("alerts") or []:
        if not isinstance(alert, dict) or alert.get("status") != "firing":
            continue
        line = _line_for(alert)
        # Two alerts with the same sentence (one rule firing for two sensors
        # with no label in the text) are one thing to say.
        if line and line not in lines:
            lines.append(line)
    return lines[:MAX_SPOKEN_PER_POST], max(0, len(lines) - MAX_SPOKEN_PER_POST)


def _publish(messages: list[dict]) -> None:
    # Imported here so that spoken_lines() can be tested with nothing installed.
    import paho.mqtt.publish as mqtt_publish
    from config import MQTT_BROKER, MQTT_PORT

    mqtt_publish.multiple(messages, hostname=MQTT_BROKER, port=MQTT_PORT)


def announce(lines: list[str], publish=_publish) -> None:
    """Hand the lines to the voice service. Raises if the broker is unreachable."""
    if not lines:
        return
    publish([
        {"topic": ANNOUNCE_TOPIC, "payload": json.dumps({"message": line})}
        for line in lines
    ])
