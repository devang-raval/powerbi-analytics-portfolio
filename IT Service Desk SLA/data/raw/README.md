# Raw data

The raw file isn't committed. Download the [Incident management process enriched event log](https://archive.ics.uci.edu/dataset/498/incident+management+process+enriched+event+log) from the UCI Machine Learning Repository and put `incident_event_log.csv` (46 MB, 141,712 rows, 36 columns) in this folder.

`src/step1_ingest_profile.py` checks the columns against the expected schema and records the file's MD5 in `reports/data_profile.md`, so you can confirm you have the same version.
