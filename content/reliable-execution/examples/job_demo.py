"""Persist a toy job and its write under one SQLite transaction."""

from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory


def init(connection):
    connection.executescript("""
        CREATE TABLE jobs (
            id TEXT PRIMARY KEY,
            status TEXT NOT NULL,
            deadline INTEGER NOT NULL
        );
        CREATE TABLE reviews (
            job_id TEXT PRIMARY KEY REFERENCES jobs(id),
            record_id TEXT NOT NULL
        );
        INSERT INTO jobs VALUES
            ('job-1', 'queued', 120),
            ('job-2', 'cancel_requested', 120),
            ('job-3', 'queued', 120);
    """)


def handle(connection, job_id, record_id, now):
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        status, deadline = connection.execute(
            "SELECT status, deadline FROM jobs WHERE id = ?", (job_id,)
        ).fetchone()
        if status == "done":
            previous = connection.execute(
                "SELECT record_id FROM reviews WHERE job_id = ?", (job_id,)
            ).fetchone()[0]
            return "ALREADY_DONE" if previous == record_id else "CONFLICT"
        if status == "cancel_requested" or status == "cancelled":
            connection.execute("UPDATE jobs SET status = 'cancelled' WHERE id = ?", (job_id,))
            return "CANCELLED"
        if now >= deadline or status == "expired":
            connection.execute("UPDATE jobs SET status = 'expired' WHERE id = ?", (job_id,))
            return "EXPIRED"

        connection.execute("INSERT INTO reviews VALUES (?, ?)", (job_id, record_id))
        connection.execute("UPDATE jobs SET status = 'done' WHERE id = ?", (job_id,))
        return "APPLIED"


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        database = Path(directory) / "jobs.db"
        with closing(sqlite3.connect(database)) as connection:
            init(connection)
            first = handle(connection, "job-1", "paper-001", now=20)
            assert first == "APPLIED"
            print(f"before lost ack: {first}")

        # Simulate redelivery from a queue after completion and loss of the acknowledgement.
        with closing(sqlite3.connect(database)) as connection:
            for label, job, record, now, expected in [
                ("redelivery", "job-1", "paper-001", 25, "ALREADY_DONE"),
                ("changed_record", "job-1", "paper-002", 25, "CONFLICT"),
                ("cancelled", "job-2", "paper-001", 25, "CANCELLED"),
                ("expired", "job-3", "paper-001", 120, "EXPIRED"),
            ]:
                result = handle(connection, job, record, now)
                assert result == expected
                print(f"{label}: {result}")
            assert connection.execute("SELECT count(*) FROM reviews").fetchone()[0] == 1
            print("review_rows=1")
