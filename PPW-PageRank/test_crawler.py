import sys
from datetime import datetime
from app import create_app
from app.crawler.extractor import Extractor
from app.crawler.fetcher import Fetcher, validate_url_safety
from app.crawler.crawler_engine import CrawlerEngine
from app.crawler.url_normalizer import (
    compute_url_hash,
    get_domain,
    is_valid_http_url,
    normalize_url,
)
from app.extensions import db
from app.models import CrawlLog, CrawlSession, Link, Page


class MockFetcher:
    """Mock HTTP Fetcher for testing BFS crawling deterministically without network access."""

    def __init__(self):
        self.mock_web = {
            "https://trunojoyo.ac.id/": {
                "success": True,
                "status_code": 200,
                "content_type": "text/html",
                "html": """
                    <html><head><title>Universitas Trunojoyo Madura</title></head>
                    <body>
                        <a href="/tentang">Tentang Kampus</a>
                        <a href="/akademik">Akademik</a>
                        <a href="https://external.org/partner">Mitra Luar</a>
                        <a href="/tentang">Tentang Duplikat</a>
                        <a href="javascript:void(0)">Javascript</a>
                        <a href="mailto:info@trunojoyo.ac.id">Email</a>
                    </body></html>
                """,
                "final_url": "https://trunojoyo.ac.id/",
                "error_message": None,
            },
            "https://trunojoyo.ac.id/tentang": {
                "success": True,
                "status_code": 200,
                "content_type": "text/html",
                "html": """
                    <html><head><title>Tentang UTM</title></head>
                    <body>
                        <a href="/">Beranda</a>
                        <a href="/akademik">Akademik</a>
                    </body></html>
                """,
                "final_url": "https://trunojoyo.ac.id/tentang",
                "error_message": None,
            },
            "https://trunojoyo.ac.id/akademik": {
                "success": True,
                "status_code": 200,
                "content_type": "text/html",
                "html": """
                    <html><head><title>Fakultas & Prodi</title></head>
                    <body>
                        <a href="/">Beranda</a>
                        <a href="/kontak">Kontak Kami</a>
                    </body></html>
                """,
                "final_url": "https://trunojoyo.ac.id/akademik",
                "error_message": None,
            },
            "https://external.org/partner": {
                "success": True,
                "status_code": 200,
                "content_type": "text/html",
                "html": """
                    <html><head><title>Partner Site</title></head>
                    <body>
                        <a href="https://trunojoyo.ac.id/">Kembali ke UTM</a>
                    </body></html>
                """,
                "final_url": "https://external.org/partner",
                "error_message": None,
            },
            "https://trunojoyo.ac.id/kontak": {
                "success": False,
                "status_code": 404,
                "content_type": "text/html",
                "html": None,
                "final_url": "https://trunojoyo.ac.id/kontak",
                "error_message": "HTTP Status 404",
            },
        }

    def fetch(self, url: str) -> dict:
        if url in self.mock_web:
            return self.mock_web[url]
        return {
            "success": False,
            "status_code": 404,
            "content_type": "text/html",
            "html": None,
            "final_url": url,
            "error_message": f"404 Not Found in mock: {url}",
        }


def run_tests():
    print("=" * 65)
    print("       PENGUJIAN MODUL WEB CRAWLER (TAHAP 3)")
    print("=" * 65)

    all_passed = True

    # 1. Test URL Normalizer
    print("\n[1] PENGUJIAN URL NORMALIZER & HASH")
    test_cases = [
        ("https://trunojoyo.ac.id", "https://trunojoyo.ac.id/"),
        ("https://trunojoyo.ac.id/", "https://trunojoyo.ac.id/"),
        ("https://trunojoyo.ac.id:443/prodi", "https://trunojoyo.ac.id/prodi"),
        ("http://trunojoyo.ac.id:80/prodi", "http://trunojoyo.ac.id/prodi"),
        ("https://trunojoyo.ac.id/path/#section", "https://trunojoyo.ac.id/path"),
        ("https://trunojoyo.ac.id/path/?b=2&a=1", "https://trunojoyo.ac.id/path?a=1&b=2"),
        ("https://trunojoyo.ac.id/document.pdf", None),
        ("mailto:admin@trunojoyo.ac.id", None),
        ("javascript:void(0)", None),
    ]

    for raw, expected in test_cases:
        res = normalize_url(raw)
        if res == expected:
            print(f"    [OK] Normalisasi: {raw:35} -> {str(res)}")
        else:
            print(f"    [FAIL] Normalisasi: {raw} -> Expected {expected}, got {res}")
            all_passed = False

    # Test SHA-256 length & consistency
    h1 = compute_url_hash("https://trunojoyo.ac.id/")
    h2 = compute_url_hash("https://trunojoyo.ac.id/")
    if len(h1) == 64 and h1 == h2:
        print(f"    [OK] SHA-256 Hash konsisten (64 char): {h1[:16]}...")
    else:
        print("    [FAIL] SHA-256 Hash gagal!")
        all_passed = False

    # 2. Test SSRF Security Validator
    print("\n[2] PENGUJIAN KEAMANAN SSRF")
    ssrf_targets = [
        ("http://localhost:8080/", False),
        ("http://127.0.0.1/", False),
        ("http://10.0.0.1/", False),
        ("http://192.168.1.1/secret", False),
        ("http://169.254.169.254/latest/meta-data/", False),
    ]

    for url, expected_safe in ssrf_targets:
        is_safe, reason = validate_url_safety(url)
        if is_safe == expected_safe:
            print(f"    [OK] SSRF Block: {url:40} -> Diblokir ({reason})")
        else:
            print(f"    [FAIL] SSRF Block: {url} -> Harusnya diblokir!")
            all_passed = False

    # 3. Test HTML Extractor
    print("\n[3] PENGUJIAN HTML EXTRACTOR")
    sample_html = """
        <html>
            <head><title>   Portal Mahasiswa UTM   </title></head>
            <body>
                <a href="/profil">Profil Kami</a>
                <a href="/profil">Profil Duplikat</a>
                <a href="https://external.com/">External Partner</a>
                <a href="mailto:test@utm.ac.id">Mailto Link</a>
                <a href="#skip">Fragment</a>
            </body>
        </html>
    """
    extracted = Extractor.extract(sample_html, "https://trunojoyo.ac.id/")
    if extracted["title"] == "Portal Mahasiswa UTM":
        print(f"    [OK] Judul halaman diekstrak: '{extracted['title']}'")
    else:
        print(f"    [FAIL] Judul salah: '{extracted['title']}'")
        all_passed = False

    # Expected: 2 links (profil and external.com, deduplicated and filtered)
    if len(extracted["links"]) == 2:
        print(f"    [OK] Filter & deduplikasi hyperlink: {len(extracted['links'])} link valid diekstrak.")
    else:
        print(f"    [FAIL] Jumlah link tidak sesuai: {len(extracted['links'])}")
        all_passed = False

    # 4. Test BFS Engine Traversal & Database Persistence with MockFetcher
    print("\n[4] PENGUJIAN BFS ENGINE & DATABASE PERSISTENCE (MOCK)")
    app = create_app()
    with app.app_context():
        # Create a test session
        test_session = CrawlSession(
            start_url="https://trunojoyo.ac.id/",
            max_pages=3,
            status="pending",
        )
        db.session.add(test_session)
        db.session.commit()
        session_id = test_session.id
        print(f"    [INFO] Sesi uji dibuat di MySQL: Session ID #{session_id}")

        try:
            mock_fetcher = MockFetcher()
            engine = CrawlerEngine(
                session_id=session_id,
                start_url="https://trunojoyo.ac.id/",
                max_pages=3,
                request_delay=0.0,
                respect_robots=False,  # disabled for mock domain
                custom_fetcher=mock_fetcher,
            )

            result = engine.run()

            # Verify Crawler Execution
            print(f"    [OK] BFS Selesai. Status Sesi: {result['status']}")
            print(f"         Total Berhasil : {result['total_crawled']} (Target max: 3)")
            print(f"         Total Gagal    : {result['total_failed']}")
            print(f"         Total Ditemukan: {result['total_discovered']}")

            if result["total_crawled"] == 3:
                print("    [OK] Pembatasan max_pages=3 terbukti tepat berhenti di 3 halaman.")
            else:
                print(f"    [FAIL] Total crawled {result['total_crawled']} != 3")
                all_passed = False

            # Verify Database Records
            pages_in_db = Page.query.filter_by(session_id=session_id).all()
            links_in_db = Link.query.filter_by(session_id=session_id).all()
            logs_in_db = CrawlLog.query.filter_by(session_id=session_id).all()

            print(f"    [OK] Tabel 'pages'       : {len(pages_in_db)} baris tersimpan untuk sesi #{session_id}")
            print(f"    [OK] Tabel 'links'       : {len(links_in_db)} baris tersimpan untuk sesi #{session_id}")
            print(f"    [OK] Tabel 'crawl_logs'  : {len(logs_in_db)} catatan log tersimpan")

            # Check that target_page_id resolution worked
            resolved_links = [l for l in links_in_db if l.target_page_id is not None]
            print(f"    [OK] Resolusi target_page_id: {len(resolved_links)} link berhasil dipetakan ke page_id.")

            # Check session updated status in DB
            db_session = db.session.get(CrawlSession, session_id)
            if db_session.status == "completed" and db_session.total_crawled == 3:
                print("    [OK] Status sesi MySQL terverifikasi 'completed' dengan total_crawled=3.")
            else:
                print("    [FAIL] Status sesi di DB tidak sesuai!")
                all_passed = False

        except Exception as e:
            print(f"    [ERROR] Eksekusi crawler gagal: {e}")
            all_passed = False

    # 5. Test Integration via Flask Client POST /crawling/start
    print("\n[5] PENGUJIAN INTEGRASI ROUTE CRAWLING")
    client = app.test_client()

    # GET /crawling
    res_get = client.get("/crawling")
    if res_get.status_code == 200 and "Web Crawling" in res_get.text:
        print("    [OK] GET /crawling -> Halaman memuat riwayat dan form dengan benar.")
    else:
        print(f"    [FAIL] GET /crawling -> Status {res_get.status_code}")
        all_passed = False

    # Test Validation POST /crawling/start with invalid URL
    res_invalid = client.post(
        "/crawling/start",
        data={"start_url": "ftp://trunojoyo.ac.id", "max_pages": 300},
        follow_redirects=True,
    )
    if "Format URL awal tidak valid" in res_invalid.text:
        print("    [OK] POST /crawling/start -> Validasi URL awal berhasil menolak skema non-HTTP.")
    else:
        print("    [FAIL] POST /crawling/start -> Validasi gagal menolak!")
        all_passed = False

    print("\n" + "=" * 65)
    if all_passed:
        print("     HASIL: SEMUA PENGUJIAN TAHAP 3 BERHASIL (100% PASS)")
    else:
        print("     HASIL: DITEMUKAN KEGAGALAN DALAM PENGUJIAN TAHAP 3")
    print("=" * 65)

    return all_passed


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
