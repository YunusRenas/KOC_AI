import csv
import hashlib
import json
import os
from datetime import date, datetime
from decimal import Decimal

from db import get_connection
from unified_schema_setup import setup_unified_football_schema
from unified_csv_import_schema_setup import setup_unified_csv_import_schema


class UnifiedCsvImportService:
    def _json_default(self, value):
        if isinstance(value, (datetime, date)):
            return value.isoformat()

        if isinstance(value, Decimal):
            return float(value)

        return str(value)

    def _safe_json(self, value):
        if value is None:
            return json.dumps({}, ensure_ascii=False)

        return json.dumps(
            value,
            ensure_ascii=False,
            default=self._json_default
        )

    def _calculate_file_hash(self, file_path):
        sha256 = hashlib.sha256()

        with open(file_path, "rb") as file:
            while True:
                chunk = file.read(1024 * 1024)

                if not chunk:
                    break

                sha256.update(chunk)

        return sha256.hexdigest()

    def _detect_delimiter(self, file_path, encoding):
        with open(file_path, "r", encoding=encoding, newline="") as file:
            sample = file.read(4096)

        possible_delimiters = [",", ";", "\t", "|"]

        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=possible_delimiters)
            return dialect.delimiter
        except Exception:
            comma_count = sample.count(",")
            semicolon_count = sample.count(";")
            tab_count = sample.count("\t")

            if semicolon_count > comma_count and semicolon_count > tab_count:
                return ";"

            if tab_count > comma_count:
                return "\t"

            return ","

    def _normalize_row(self, row):
        normalized = {}

        for key, value in row.items():
            clean_key = str(key).strip() if key is not None else ""

            if clean_key == "":
                clean_key = "unknown_column"

            if isinstance(value, str):
                clean_value = value.strip()

                if clean_value == "":
                    clean_value = None
            else:
                clean_value = value

            normalized[clean_key] = clean_value

        return normalized

    def _get_or_create_source(
        self,
        cursor,
        source_code,
        source_name,
        source_type,
        description
    ):
        cursor.execute(
            """
            INSERT INTO unified_data_sources (
                source_code,
                source_name,
                source_type,
                description,
                is_active,
                updated_at
            )
            VALUES (%s, %s, %s, %s, TRUE, CURRENT_TIMESTAMP)
            ON CONFLICT (source_code)
            DO UPDATE SET
                source_name = EXCLUDED.source_name,
                source_type = EXCLUDED.source_type,
                description = EXCLUDED.description,
                is_active = TRUE,
                updated_at = CURRENT_TIMESTAMP
            RETURNING id;
            """,
            (
                source_code,
                source_name,
                source_type,
                description
            )
        )

        return cursor.fetchone()[0]

    def _start_import_log(self, cursor, source_id, import_type, file_name):
        cursor.execute(
            """
            INSERT INTO unified_import_logs (
                source_id,
                import_type,
                status,
                file_name,
                started_at
            )
            VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP)
            RETURNING id;
            """,
            (
                source_id,
                import_type,
                "STARTED",
                file_name
            )
        )

        return cursor.fetchone()[0]

    def _finish_import_log(
        self,
        cursor,
        log_id,
        status,
        records_found,
        records_inserted,
        records_updated,
        error_message=None
    ):
        cursor.execute(
            """
            UPDATE unified_import_logs
            SET
                status = %s,
                records_found = %s,
                records_inserted = %s,
                records_updated = %s,
                error_message = %s,
                finished_at = CURRENT_TIMESTAMP
            WHERE id = %s;
            """,
            (
                status,
                records_found,
                records_inserted,
                records_updated,
                error_message,
                log_id
            )
        )

    def import_csv_to_raw(
        self,
        file_path,
        source_code,
        source_name,
        source_type="CSV_DATASET",
        description="CSV/Kaggle/GitHub futbol veri seti.",
        encoding="utf-8-sig",
        delimiter=None,
        max_rows=None
    ):
        setup_unified_football_schema()
        setup_unified_csv_import_schema()

        connection = None
        log_id = None

        try:
            if not os.path.exists(file_path):
                return {
                    "ok": False,
                    "message": f"Dosya bulunamadı: {file_path}",
                    "records_found": 0,
                    "records_inserted": 0
                }

            connection = get_connection()
            cursor = connection.cursor()

            source_id = self._get_or_create_source(
                cursor=cursor,
                source_code=source_code,
                source_name=source_name,
                source_type=source_type,
                description=description
            )

            file_name = os.path.basename(file_path)

            log_id = self._start_import_log(
                cursor=cursor,
                source_id=source_id,
                import_type="RAW_CSV_IMPORT",
                file_name=file_name
            )

            file_hash = self._calculate_file_hash(file_path)

            if delimiter is None:
                delimiter = self._detect_delimiter(
                    file_path=file_path,
                    encoding=encoding
                )

            with open(file_path, "r", encoding=encoding, newline="") as file:
                reader = csv.DictReader(file, delimiter=delimiter)

                fieldnames = reader.fieldnames or []

                cursor.execute(
                    """
                    INSERT INTO unified_raw_import_files (
                        source_id,
                        file_name,
                        file_path,
                        file_hash,
                        delimiter,
                        encoding,
                        total_rows,
                        columns_json,
                        status,
                        updated_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, 0, %s::jsonb, %s, CURRENT_TIMESTAMP)
                    ON CONFLICT (source_id, file_hash)
                    DO UPDATE SET
                        file_name = EXCLUDED.file_name,
                        file_path = EXCLUDED.file_path,
                        delimiter = EXCLUDED.delimiter,
                        encoding = EXCLUDED.encoding,
                        columns_json = EXCLUDED.columns_json,
                        status = EXCLUDED.status,
                        updated_at = CURRENT_TIMESTAMP
                    RETURNING id;
                    """,
                    (
                        source_id,
                        file_name,
                        file_path,
                        file_hash,
                        delimiter,
                        encoding,
                        self._safe_json(fieldnames),
                        "IMPORTED"
                    )
                )

                import_file_id = cursor.fetchone()[0]

                cursor.execute(
                    """
                    DELETE FROM unified_raw_import_rows
                    WHERE import_file_id = %s;
                    """,
                    (import_file_id,)
                )

                records_found = 0
                records_inserted = 0

                for row_number, row in enumerate(reader, start=1):
                    if max_rows is not None and records_found >= max_rows:
                        break

                    records_found += 1

                    normalized_row = self._normalize_row(row)

                    cursor.execute(
                        """
                        INSERT INTO unified_raw_import_rows (
                            import_file_id,
                            source_id,
                            row_number,
                            raw_data,
                            updated_at
                        )
                        VALUES (%s, %s, %s, %s::jsonb, CURRENT_TIMESTAMP)
                        ON CONFLICT (import_file_id, row_number)
                        DO UPDATE SET
                            raw_data = EXCLUDED.raw_data,
                            updated_at = CURRENT_TIMESTAMP;
                        """,
                        (
                            import_file_id,
                            source_id,
                            row_number,
                            self._safe_json(normalized_row)
                        )
                    )

                    records_inserted += 1

            cursor.execute(
                """
                UPDATE unified_raw_import_files
                SET
                    total_rows = %s,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = %s;
                """,
                (
                    records_found,
                    import_file_id
                )
            )

            self._finish_import_log(
                cursor=cursor,
                log_id=log_id,
                status="SUCCESS",
                records_found=records_found,
                records_inserted=records_inserted,
                records_updated=0,
                error_message=None
            )

            connection.commit()

            return {
                "ok": True,
                "source_id": source_id,
                "import_file_id": import_file_id,
                "file_name": file_name,
                "file_hash": file_hash,
                "delimiter": delimiter,
                "encoding": encoding,
                "columns": fieldnames,
                "records_found": records_found,
                "records_inserted": records_inserted,
                "message": "CSV dosyası raw import tablosuna aktarıldı."
            }

        except Exception as error:
            if connection:
                connection.rollback()

            try:
                if connection and log_id:
                    cursor = connection.cursor()

                    self._finish_import_log(
                        cursor=cursor,
                        log_id=log_id,
                        status="FAILED",
                        records_found=0,
                        records_inserted=0,
                        records_updated=0,
                        error_message=str(error)
                    )

                    connection.commit()
            except Exception:
                pass

            return {
                "ok": False,
                "message": str(error),
                "records_found": 0,
                "records_inserted": 0
            }

        finally:
            if connection:
                connection.close()

    def get_raw_import_summary(self):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            cursor.execute("SELECT COUNT(*) FROM unified_raw_import_files;")
            file_count = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM unified_raw_import_rows;")
            row_count = cursor.fetchone()[0]

            cursor.execute(
                """
                SELECT
                    ds.source_code,
                    ds.source_name,
                    f.file_name,
                    f.total_rows,
                    f.delimiter,
                    f.encoding,
                    f.created_at,
                    f.updated_at
                FROM unified_raw_import_files f
                JOIN unified_data_sources ds
                    ON ds.id = f.source_id
                ORDER BY f.updated_at DESC
                LIMIT 20;
                """
            )

            columns = [description[0] for description in cursor.description]
            rows = cursor.fetchall()

            files = []

            for row in rows:
                item = {}

                for index, column in enumerate(columns):
                    value = row[index]

                    try:
                        if column.endswith("_at") and value is not None:
                            value = value.isoformat()
                    except Exception:
                        value = str(value)

                    item[column] = value

                files.append(item)

            return {
                "ok": True,
                "file_count": file_count,
                "row_count": row_count,
                "files": files,
                "message": "Raw CSV import özeti getirildi."
            }

        except Exception as error:
            return {
                "ok": False,
                "file_count": 0,
                "row_count": 0,
                "files": [],
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()