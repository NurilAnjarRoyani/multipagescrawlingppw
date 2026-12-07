import sys
from app import create_app
from app.extensions import db


def run_tests():
    print("=" * 65)
    print("       PENGUJIAN SISTEM ROUTE & TEMPLATE (TAHAP 2)")
    print("=" * 65)

    app = create_app()
    client = app.test_client()

    routes_to_test = [
        ("Dashboard (Root)", "/", 200, "Dashboard"),
        ("Dashboard (Alias)", "/dashboard", 200, "Dashboard"),
        ("Web Crawling", "/crawling", 200, "Web Crawling"),
        ("Data Website", "/pages", 200, "Data Website"),
        ("Data Website Search", "/pages?q=test", 200, "Data Website"),
        ("Graph Visualization", "/graph", 200, "Graph Visualization"),
        ("Adjacency Matrix", "/adjacency-matrix", 200, "Adjacency Matrix"),
        ("Graph Analysis", "/analysis", 200, "Graph Analysis"),
        ("PageRank Analysis", "/pagerank", 200, "PageRank Analysis"),
        ("Top 10 Ranking", "/top-ranking", 200, "Top 10 Ranking"),
        ("Download Results", "/download", 200, "Download Results"),
    ]

    all_passed = True

    print("\n[1] PENGUJIAN AKSES ROUTE (HTTP GET)")
    for name, path, expected_status, expected_text in routes_to_test:
        try:
            res = client.get(path)
            if res.status_code == expected_status and expected_text in res.text:
                print(f"    [OK] {name:22} -> Path: {path:20} [Status: {res.status_code}]")
            else:
                print(
                    f"    [FAIL] {name:20} -> Path: {path:20} "
                    f"[Expected {expected_status}, got {res.status_code}]"
                )
                all_passed = False
        except Exception as e:
            print(f"    [ERROR] {name:20} -> {e}")
            all_passed = False

    print("\n[2] PENGUJIAN VALIDASI FORM WEB CRAWLING (HTTP POST)")
    # Valid submission (mock service so we test route handling without sending real web requests)
    from unittest.mock import patch
    try:
        with patch("app.routes.crawling.CrawlingService.start_crawling") as mock_crawl:
            mock_crawl.return_value = {
                "session_id": 999,
                "status": "completed",
                "total_crawled": 5,
                "total_failed": 0,
                "total_discovered": 10,
            }
            res = client.post(
                "/crawling/start",
                data={"start_url": "https://trunojoyo.ac.id/", "max_pages": 100},
                follow_redirects=True,
            )
            if res.status_code == 200 and "Sesi crawling #999 selesai" in res.text:
                print("    [OK] POST Form Valid    -> Route memproses form dan menampilkan hasil dengan benar.")
            else:
                print(f"    [FAIL] POST Form Valid  -> Status {res.status_code}")
                all_passed = False
    except Exception as e:
        print(f"    [ERROR] POST Form Valid -> {e}")
        all_passed = False

    # Invalid URL submission
    try:
        res = client.post(
            "/crawling/start",
            data={"start_url": "ftp://invalid-url", "max_pages": 100},
            follow_redirects=True,
        )
        if res.status_code == 200 and "Format URL awal tidak valid" in res.text:
            print("    [OK] POST Invalid URL   -> Validasi skema URL berhasil menolak input.")
        else:
            print(f"    [FAIL] POST Invalid URL -> Status {res.status_code}")
            all_passed = False
    except Exception as e:
        print(f"    [ERROR] POST Invalid URL -> {e}")
        all_passed = False

    # Invalid Max Pages (> 300)
    try:
        res = client.post(
            "/crawling/start",
            data={"start_url": "https://trunojoyo.ac.id/", "max_pages": 500},
            follow_redirects=True,
        )
        if res.status_code == 200 and "1 hingga 300" in res.text:
            print("    [OK] POST Max Pages >300-> Validasi batas maksimal halaman berhasil.")
        else:
            print(f"    [FAIL] POST Max Pages   -> Status {res.status_code}")
            all_passed = False
    except Exception as e:
        print(f"    [ERROR] POST Max Pages   -> {e}")
        all_passed = False

    print("\n[3] PENGUJIAN FORM PAGERANK (HTTP POST)")
    try:
        res = client.post(
            "/pagerank/calculate",
            data={"damping_factor": "0.85", "max_iterations": "100", "tolerance": "0.000001"},
            follow_redirects=True,
        )
        if res.status_code == 200 and ("Parameter tervalidasi" in res.text or "berhasil" in res.text):
            print("    [OK] POST PageRank Valid -> Parameter & kalkulasi PageRank berhasil diproses.")
        else:
            print(f"    [FAIL] POST PageRank Valid -> Status {res.status_code}")
            all_passed = False
    except Exception as e:
        print(f"    [ERROR] POST PageRank Valid -> {e}")
        all_passed = False

    print("\n[4] PENGUJIAN ASSETS STATIC")
    try:
        css_res = client.get("/static/css/style.css")
        js_res = client.get("/static/js/main.js")
        if css_res.status_code == 200 and js_res.status_code == 200:
            print(f"    [OK] CSS Stylesheet     -> /static/css/style.css ({len(css_res.data)} bytes)")
            print(f"    [OK] JavaScript Client  -> /static/js/main.js ({len(js_res.data)} bytes)")
        else:
            print(f"    [FAIL] Static Assets    -> CSS {css_res.status_code}, JS {js_res.status_code}")
            all_passed = False
    except Exception as e:
        print(f"    [ERROR] Static Assets   -> {e}")
        all_passed = False

    print("\n" + "=" * 65)
    if all_passed:
        print("     HASIL: SEMUA PENGUJIAN TAHAP 2 BERHASIL (100% PASS)")
    else:
        print("     HASIL: DITEMUKAN KEGAGALAN DALAM PENGUJIAN TAHAP 2")
    print("=" * 65)

    return all_passed


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
