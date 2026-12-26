"""Tests for alerts.py. Standard library only:

    cd brain && python3 -m unittest discover -s tests -v
"""

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import alerts  # noqa: E402


def firing(alertname="HotTubTemperatureLow", **annotations):
    return {"status": "firing", "labels": {"alertname": alertname}, "annotations": annotations}


class SpokenLines(unittest.TestCase):
    def test_says_the_spoken_annotation_not_the_summary(self):
        payload = {"alerts": [firing(spoken="The hot tub is cold.", summary="33C for 30m")]}
        self.assertEqual(alerts.spoken_lines(payload), (["The hot tub is cold."], 0))

    def test_reads_the_summary_when_there_is_no_spoken_annotation(self):
        payload = {"alerts": [firing(summary="Disk is failing")]}
        self.assertEqual(alerts.spoken_lines(payload), (["Disk is failing"], 0))

    def test_an_alert_with_no_annotations_is_named_in_words(self):
        payload = {"alerts": [{"status": "firing", "labels": {"alertname": "HotTubTemperatureLow"}}]}
        self.assertEqual(alerts.spoken_lines(payload), (["Alert: Hot Tub Temperature Low"], 0))

    def test_a_resolved_alert_is_not_spoken(self):
        resolved = dict(firing(spoken="The hot tub is cold."), status="resolved")
        self.assertEqual(alerts.spoken_lines({"status": "resolved", "alerts": [resolved]}), ([], 0))

    def test_only_the_firing_alerts_of_a_mixed_call_are_spoken(self):
        resolved = dict(firing(spoken="The pump house is freezing."), status="resolved")
        payload = {"alerts": [resolved, firing(spoken="The hot tub is cold.")]}
        self.assertEqual(alerts.spoken_lines(payload), (["The hot tub is cold."], 0))

    def test_the_same_sentence_twice_is_said_once(self):
        payload = {"alerts": [firing(spoken="A sensor is cold."), firing(spoken="A sensor is cold.")]}
        self.assertEqual(alerts.spoken_lines(payload), (["A sensor is cold."], 0))

    def test_a_storm_is_cut_to_the_limit_and_the_rest_counted(self):
        payload = {"alerts": [firing(spoken=f"Alert number {n}.") for n in range(1, 8)]}
        lines, left_out = alerts.spoken_lines(payload)
        self.assertEqual(lines, ["Alert number 1.", "Alert number 2.", "Alert number 3."])
        self.assertEqual(left_out, 4)

    def test_line_breaks_and_runs_of_spaces_become_one_space(self):
        payload = {"alerts": [firing(spoken="  The hot tub\n  is   cold. ")]}
        self.assertEqual(alerts.spoken_lines(payload), (["The hot tub is cold."], 0))

    def test_a_long_line_is_cut_at_a_word(self):
        payload = {"alerts": [firing(summary="word " * 200)]}
        (line,), _ = alerts.spoken_lines(payload)
        self.assertLessEqual(len(line), alerts.MAX_LINE_CHARS)
        self.assertTrue(line.endswith("word"))

    def test_a_call_with_no_alerts_says_nothing(self):
        for payload in ({}, {"alerts": []}, {"alerts": None}, {"alerts": ["not an alert"]}):
            self.assertEqual(alerts.spoken_lines(payload), ([], 0))


class Announce(unittest.TestCase):
    def test_each_line_goes_to_the_topic_the_voice_service_announces(self):
        sent = []
        alerts.announce(["The hot tub is cold.", "The pump house is freezing."], publish=sent.extend)
        self.assertEqual([m["topic"] for m in sent], ["voice-assistant/timer"] * 2)
        # The voice service reads the sentence from the "message" key.
        self.assertEqual(
            [json.loads(m["payload"]) for m in sent],
            [{"message": "The hot tub is cold."}, {"message": "The pump house is freezing."}],
        )

    def test_nothing_to_say_does_not_touch_the_broker(self):
        def publish(messages):
            raise AssertionError("published with nothing to say")

        alerts.announce([], publish=publish)

    def test_an_unreachable_broker_is_not_swallowed(self):
        def publish(messages):
            raise ConnectionRefusedError("broker down")

        with self.assertRaises(ConnectionRefusedError):
            alerts.announce(["The hot tub is cold."], publish=publish)


if __name__ == "__main__":
    unittest.main()
