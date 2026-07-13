from db import get_connection


def setup_unified_csv_import_schema():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS unified_raw_import_files (
                id SERIAL PRIMARY KEY,
                source_id INTEGER REFERENCES unified_data_sources(id),
                file_name TEXT NOT NULL,
                file_path TEXT,
                file_hash VARCHAR(128),
                delimiter VARCHAR(10),
                encoding VARCHAR(100),
                total_rows INTEGER DEFAULT 0,
                columns_json JSONB,
                status VARCHAR(100) DEFAULT 'IMPORTED',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(source_id, file_hash)
            );
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS unified_raw_import_rows (
                id SERIAL PRIMARY KEY,
                import_file_id INTEGER NOT NULL REFERENCES unified_raw_import_files(id) ON DELETE CASCADE,
                source_id INTEGER REFERENCES unified_data_sources(id),
                row_number INTEGER NOT NULL,
                raw_data JSONB NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(import_file_id, row_number)
            );
            """
        )

        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_unified_raw_import_files_source
            ON unified_raw_import_files(source_id);
            """
        )

        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_unified_raw_import_files_hash
            ON unified_raw_import_files(file_hash);
            """
        )

        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_unified_raw_import_rows_file
            ON unified_raw_import_rows(import_file_id);
            """
        )

        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_unified_raw_import_rows_source
            ON unified_raw_import_rows(source_id);
            """
        )

        connection.commit()

        print("✅ Unified CSV import schema hazırlandı.")
        print("✅ unified_raw_import_files")
        print("✅ unified_raw_import_rows")

    except Exception as error:
        if connection:
            connection.rollback()

        print("❌ Unified CSV import schema kurulurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


if __name__ == "__main__":
    setup_unified_csv_import_schema()