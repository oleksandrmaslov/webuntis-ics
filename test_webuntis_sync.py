import datetime as dt
import tempfile
import unittest
from pathlib import Path

from webuntis_sync import add_work_days, build_ics, parse_week, write_outputs


DAY = "2026-12-03"


def period(period_id, subject, *, status="REGULAR", kind="NORMAL_TEACHING_PERIOD", **fields):
    return {
        "ids": [period_id],
        "duration": {"start": f"{DAY}T09:00", "end": f"{DAY}T09:45"},
        "type": kind,
        "status": status,
        "position2": [{"current": {"shortName": subject}}],
        **fields,
    }


def parse(*periods):
    return parse_week({"days": [{"date": DAY, "gridEntries": list(periods)}]})


class TimetableTest(unittest.TestCase):
    def test_cancelled_period_and_replacements_stay_distinct(self):
        events = parse(
            period(1, "Sport", status="CANCELLED"),
            period(2, "Deutsch", status="ADDITIONAL", kind="ADDITIONAL_PERIOD"),
            period(3, "Ethik", status="CHANGED", position1=[
                {"current": {"shortName": "Neu", "status": "ADDED"}, "removed": {"shortName": "Alt"}},
                {"current": None, "removed": {"shortName": "Abwesend"}},
            ]),
        )
        self.assertEqual(len(events), 3)
        self.assertEqual(events[0]["status"], "CANCELLED")
        self.assertEqual(events[2]["teachers"], ["Neu"])
        cancelled, additional, changed = build_ics(events).split("BEGIN:VEVENT")[1:]
        self.assertIn("SUMMARY:ENTFALL: Sport", cancelled)
        self.assertIn("TRANSP:TRANSPARENT", cancelled)
        self.assertIn("SUMMARY:ZUSATZ: Deutsch", additional)
        self.assertIn("SUMMARY:VERTRETUNG: Ethik", changed)
        self.assertIn("Alt\\, Abwesend → Neu", changed)

    def test_notes_and_structured_exam_are_visible(self):
        events = parse(
            period(1, "ITS", notesAll="Test Lernsituation 1+2", texts=[
                {"type": "NOTES_FOR_ALL", "text": "Test Lernsituation 1+2"},
            ]),
            period(2, "Deutsch", kind="EXAM", lessonInfo="Klassenarbeit zur Kommunikation"),
            period(3, "Ethik", texts=[{"type": "NOTES_FOR_ALL", "text": "Abgabe der Referate"}]),
            period(4, "Politik", notesAll="Material im Kursordner"),
            period(5, "Mathe", status="CANCELLED", notesAll="Test zur Wiederholung"),
        )
        self.assertEqual(events[0]["notes"], "Test Lernsituation 1+2")
        self.assertEqual([event["note_label"] for event in events],
                         ["Test", "Klassenarbeit", "Abgabe", "Notiz", "Test"])
        test, exam, deadline, note, cancelled = build_ics(events).split("BEGIN:VEVENT")[1:]
        self.assertIn("SUMMARY:TEST: ITS", test)
        self.assertIn("DESCRIPTION:Test: Test Lernsituation 1+2", test)
        self.assertIn("CATEGORIES:Test", test)
        self.assertIn("PRIORITY:1", test)
        self.assertIn("SUMMARY:KLASSENARBEIT: Deutsch", exam)
        self.assertIn("SUMMARY:ABGABE: Ethik", deadline)
        self.assertIn("SUMMARY:NOTIZ: Politik", note)
        self.assertIn("SUMMARY:ENTFALL · NOTIZ: Mathe", cancelled)
        self.assertNotIn("PRIORITY:", cancelled)
        exam_only = [events[1]]
        add_work_days(exam_only, dt.date.fromisoformat(DAY), dt.date.fromisoformat(DAY))
        self.assertEqual(len(exam_only), 1)

    def test_move_and_room_change_have_context(self):
        events = parse(
            period(1, "Sport", status="CANCELLED", moved={"start": f"{DAY}T11:00"}),
            period(2, "Sport", status="ADDITIONAL", kind="ADDITIONAL_PERIOD",
                   duration={"start": f"{DAY}T11:00", "end": f"{DAY}T11:45"},
                   moved={"start": f"{DAY}T09:00"}, position3=[
                       {"current": {"shortName": "Halle 2", "status": "ADDED"},
                        "removed": {"shortName": "Halle 1"}},
                   ]),
        )
        original, moved = build_ics(events).replace("\r\n ", "").split("BEGIN:VEVENT")[1:]
        self.assertIn("SUMMARY:ENTFALL · VERLEGT: Sport", original)
        self.assertIn("DESCRIPTION:Verlegt auf 03.12.2026 um 11:00", original)
        self.assertIn("SUMMARY:VERLEGT · RAUMWECHSEL: Sport", moved)
        self.assertIn("LOCATION:Halle 2", moved)
        self.assertIn("Raumwechsel: Halle 1 → Halle 2", moved)

    def test_same_id_preserves_uid_and_detects_changes(self):
        before = parse(period(1, "Sport", status="CHANGED", position1=[{"current": {"shortName": "Alt"}}]))
        after = parse(period(1, "Deutsch", status="CHANGED", position1=[{"current": {"shortName": "Neu"}}]))
        now = dt.datetime(2026, 12, 3, 5)
        with tempfile.TemporaryDirectory() as output:
            write_outputs(output, {}, before, now)
            changed, changes = write_outputs(output, {}, after, now + dt.timedelta(hours=1))
            self.assertTrue(changed)
            self.assertIn("title: Sport -> Deutsch", changes[0])
            self.assertIn("teachers:", changes[0])
            self.assertEqual(before[0]["uid_key"], after[0]["uid_key"])
            self.assertEqual(write_outputs(output, {}, after, now + dt.timedelta(hours=2)), (False, []))

    def test_renderer_update_publishes_without_timetable_changes(self):
        events = parse(period(1, "Sport", status="CANCELLED"))
        now = dt.datetime(2026, 12, 3, 5)
        with tempfile.TemporaryDirectory() as output:
            write_outputs(output, {}, events, now)
            Path(output, "schedule.ics").write_text("old feed")
            self.assertEqual(write_outputs(output, {}, events, now + dt.timedelta(hours=1)), (True, []))
            self.assertEqual(write_outputs(output, {}, events, now + dt.timedelta(hours=2)), (False, []))


if __name__ == "__main__":
    unittest.main()
