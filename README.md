# WebUntis -> Apple Calendar sync

1. `export WEBUNTIS_USER=... WEBUNTIS_PASSWORD=...` (or `WEBUNTIS_COOKIE` if your school uses SSO)
2. `python3 webuntis_sync.py` -> writes `out/schedule.ics`, `out/schedule.md`, `out/snapshots/<date>.json`, `out/CHANGES.md`
3. `./remove_maker_lab.sh` (dry run), then `./remove_maker_lab.sh --delete`
4. Open `out/schedule.ics` -> Calendar asks which calendar to add to (use a dedicated one, e.g. "Berufsschule").

Subscribe for ongoing updates. The feed keeps the event UID when WebUntis keeps the same period ID.
Cancelled periods appear as `ENTFALL:` notices with the time marked free. Substitutions, subject
changes, room changes, and moved lessons have labels in the title and details in the event.

WebUntis notes appear at the top of the event description. Recognized actions such as `TEST`,
`KLASSENARBEIT`, `SCHULAUFGABE`, and `ABGABE` appear in the title and as iCalendar categories
with high priority. Other notes are marked `NOTIZ`. The labels come from WebUntis exam entries
and keywords in the notes. `CHANGES.md` records timetable changes since the last snapshot.

Automatic updates: commit this folder to a repo and run the script from a scheduled GitHub Action
(credentials as repo secrets), then subscribe Calendar to the raw `schedule.ics` URL
(File > New Calendar Subscription). That needs a public URL or a token-protected host — the
timetable contains teacher names and rooms, so decide deliberately.

Known school-year data (as of 2026-10-20): 23 weeks have entries (block schedule), from 2026-09-14 to 2027-07-09.
