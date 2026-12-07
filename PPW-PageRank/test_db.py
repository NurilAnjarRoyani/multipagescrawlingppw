import sys
from app import create_app
from app.extensions import db
from app.models import CrawlSession, Page, Link, PageRankResult, CrawlLog
from sqlalchemy import inspect, text


def run_test():
    print("=" * 65)
    print("  PENGUJIAN KONEKSI DATABASE & MODEL SQLALCHEMY (TAHAP 1)")
    print("=" * 65)

    app = create_app()
    with app.app_context():
        # 1. Test basic connection
        try:
            with db.engine.connect() as conn:
                res = conn.execute(text("SELECT DATABASE(), VERSION()")).fetchone()
                db_name, version = res[0], res[1]
                print(f"\n[1] KONEKSI KE MYSQL")
                print(f"    Status         : BERHASIL")
                print(f"    Database Aktif : {db_name}")
                print(f"    MySQL Versi    : {version}")
        except Exception as e:
            print(f"\n[FAIL] Gagal menghubungkan ke database: {e}")
            return False

        # 2. Inspect tables in database
        inspector = inspect(db.engine)
        actual_tables = inspector.get_table_names()
        print(f"\n[2] VERIFIKASI TABEL PADA DATABASE '{db_name}'")
        expected_tables = [
            "crawl_sessions",
            "pages",
            "links",
            "pagerank_results",
            "crawl_logs",
        ]

        all_present = True
        for tbl in expected_tables:
            if tbl in actual_tables:
                columns = inspector.get_columns(tbl)
                col_names = [c["name"] for c in columns]
                print(f"    [OK] Tabel '{tbl}' tersedia ({len(columns)} kolom: {', '.join(col_names[:5])}...)")
            else:
                print(f"    [FAIL] Tabel '{tbl}' TIDAK DITEMUKAN!")
                all_present = False

        if not all_present:
            return False

        # 3. Test SQLAlchemy Models Query
        print(f"\n[3] PENGUJIAN MODEL SQLALCHEMY")
        model_list = [
            ("CrawlSession", CrawlSession),
            ("Page", Page),
            ("Link", Link),
            ("PageRankResult", PageRankResult),
            ("CrawlLog", CrawlLog),
        ]

        for model_name, model_cls in model_list:
            try:
                row_count = model_cls.query.count()
                sample = model_cls.query.first()
                print(
                    f"    [OK] {model_name:16} -> Berhasil di-query. "
                    f"Total baris: {row_count} | Sample: {sample}"
                )
            except Exception as e:
                print(f"    [FAIL] {model_name:16} -> Error query: {e}")
                return False

        print("\n" + "=" * 65)
        print("  KESIMPULAN: TAHAP 1 SELESAI & TERVERIFIKASI DENGAN BAIK")
        print("=" * 65)
        return True


if __name__ == "__main__":
    success = run_test()
    sys.exit(0 if success else 1)
