from contextlib import contextmanager

from db import get_connection


class IngestRun:
    """Bir veri toplama çalışmasının sayaçları. core.ingest_runs'a yazılır."""

    def __init__(self, run_id):
        self.id = run_id
        self.items_ok = 0
        self.items_failed = 0
        self.errors = []

    def ok(self, adet=1):
        self.items_ok += adet

    def failed(self, hata):
        self.items_failed += 1

        # İlk birkaç hatayı mesajda saklamak teşhis için yeterli.
        if len(self.errors) < 5:
            self.errors.append(str(hata)[:300])

    @property
    def status(self):
        if self.items_failed == 0:
            return "ok"

        if self.items_ok == 0:
            return "failed"

        return "partial"


@contextmanager
def ingest_run(source, job, scope=None, connect=get_connection):
    """Kullanım:

        with ingest_run("transfermarkt", "injuries", "BU1") as run:
            ...
            run.ok()  /  run.failed(hata)
    """

    conn = connect()

    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "INSERT INTO core.ingest_runs (source, job, scope) VALUES (%s, %s, %s) RETURNING id;",
                (source, job, scope),
            )
            run = IngestRun(cursor.fetchone()[0])
        conn.commit()

        try:
            yield run
        except Exception as hata:
            run.failed(hata)
            _bitir(conn, run, status="failed")
            raise

        _bitir(conn, run, status=run.status)
    finally:
        conn.close()


def _bitir(conn, run, status):
    with conn.cursor() as cursor:
        cursor.execute(
            """
            UPDATE core.ingest_runs
            SET status = %s, finished_at = now(), items_ok = %s, items_failed = %s, message = %s
            WHERE id = %s;
            """,
            (status, run.items_ok, run.items_failed, " | ".join(run.errors) or None, run.id),
        )
    conn.commit()
