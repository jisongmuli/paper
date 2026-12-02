# Offline alignment experiment

Use Python 3.11 or later with SQLite 3.39 or later. From this directory, run

~~~sh
python -B check_alignment.py
python -B align_sql.py demo-postgresql.sql
~~~

The first command reconstructs the alignment table from supplied SQL. It compares native SQL bags against regenerated SQL bags for each side of every pair. It also replays the returned witnesses, checks rejection of four ineligible rotations, and checks the two-versus-one bag used to explain the guard. The script prints deterministic JSON. The SQLite version may differ from the archived record.

The second command compares the reported left-associated PostgreSQL query, rewritten into the input grammar, with a SQL representation of the erroneous plan after reassociation. The report uses four tables with two TRUE rows each. The SQL file contains declarations and two queries. The verifier generates an input database independently and includes the returned witness and the two bags in its JSON.

The three core modules and the parser come from the preceding artifact. The parser exposes parsed queries before the old aligned-only admission check. The new driver aligns inner regions, applies guarded LEFT rotations, then invokes the original bounded checker. If its limits are reached, it returns **unknown**. A pair outside the supported grammar or still lacking a common tree after normalization returns **unsupported**.

The primary case is documented in the [PostgreSQL project discussion](https://www.postgresql.org/message-id/flat/0b819232-4b50-f245-1c7d-c8c61bf41827@postgrespro.ru). This experiment runs SQL in SQLite to check semantics.
