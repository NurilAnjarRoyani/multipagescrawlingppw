import sys
import networkx as nx
from datetime import datetime
from app import create_app
from app.extensions import db
from app.graph.pagerank import PageRankCalculator, calculate_pagerank
from app.models import CrawlSession, Page, Link, PageRankResult
from app.services.pagerank_service import PageRankService


def run_tests():
    print("=" * 70)
    print("       PENGUJIAN SISTEM ALGORITMA PAGERANK & TOP 10 (TAHAP 6)")
    print("=" * 70)

    all_passed = True

    # -------------------------------------------------------------------------
    # UNIT TEST 1: GRAF KOSONG (EMPTY GRAPH)
    # -------------------------------------------------------------------------
    print("\n[UNIT 1] PENGUJIAN GRAF KOSONG")
    G_empty = nx.DiGraph()
    res_empty = calculate_pagerank(G_empty)

    assert res_empty["total_nodes"] == 0, "Empty graph total_nodes must be 0"
    assert res_empty["total_edges"] == 0, "Empty graph total_edges must be 0"
    assert res_empty["scores"] == {}, "Empty graph scores must be {}"
    assert res_empty["ranked_list"] == [], "Empty graph ranked_list must be []"
    assert res_empty["iterations"] == 0, "Empty graph iterations must be 0"
    assert res_empty["is_converged"] is True, "Empty graph should be trivially converged"
    assert res_empty["sum_scores"] == 0.0, "Empty graph sum must be 0.0"
    print("    [OK] Graf kosong ditangani dengan benar (scores={}, iters=0, converged=True).")

    # -------------------------------------------------------------------------
    # UNIT TEST 2: GRAF SATU NODE
    # -------------------------------------------------------------------------
    print("\n[UNIT 2] PENGUJIAN GRAF SATU NODE")
    G_single = nx.DiGraph()
    G_single.add_node(10, url="https://example.com/one", title="One", domain="example.com")
    res_single = calculate_pagerank(G_single)

    assert res_single["total_nodes"] == 1, "Single node total_nodes must be 1"
    assert res_single["scores"] == {10: 1.0}, "Single node score must be 1.0"
    assert len(res_single["ranked_list"]) == 1, "Ranked list must have 1 item"
    assert res_single["ranked_list"][0]["ranking_position"] == 1, "Rank must be 1"
    assert res_single["ranked_list"][0]["pagerank_score"] == 1.0, "Score must be 1.0"
    assert res_single["sum_scores"] == 1.0, "Sum must be 1.0"
    assert res_single["is_converged"] is True, "Single node must be converged"
    print("    [OK] Graf satu node terverifikasi (score=1.0, rank=1, sum=1.0).")

    # -------------------------------------------------------------------------
    # UNIT TEST 3: GRAF TANPA EDGE (ISOLATED NODES)
    # -------------------------------------------------------------------------
    print("\n[UNIT 3] PENGUJIAN GRAF TANPA EDGE")
    G_no_edges = nx.DiGraph()
    for i in [1, 2, 3, 4]:
        G_no_edges.add_node(i)
    res_no_edges = calculate_pagerank(G_no_edges)

    assert res_no_edges["total_nodes"] == 4, "Must have 4 nodes"
    assert res_no_edges["total_edges"] == 0, "Must have 0 edges"
    for nid in [1, 2, 3, 4]:
        assert abs(res_no_edges["scores"][nid] - 0.25) < 1e-6, f"Node {nid} score must be 0.25 (1/N)"
    assert abs(res_no_edges["sum_scores"] - 1.0) < 1e-6, "Sum of uniform scores must be 1.0"
    assert len(res_no_edges["ranked_list"]) == 4, "Ranked list must have 4 items"
    print("    [OK] Graf tanpa edge terverifikasi (masing-masing 1/N = 0.25, sum=1.0).")

    # -------------------------------------------------------------------------
    # UNIT TEST 4: GRAF SEDERHANA HUBUNGAN BERARAH (VALIDASI VS NETWORKX)
    # -------------------------------------------------------------------------
    print("\n[UNIT 4] PENGUJIAN DIRECTED GRAPH & VALIDASI VS NETWORKX")
    G_dir = nx.DiGraph([(1, 2), (1, 3), (2, 3), (3, 1)])
    res_dir = calculate_pagerank(G_dir, damping_factor=0.85, max_iterations=100, tolerance=1e-6)
    nx_scores = nx.pagerank(G_dir, alpha=0.85, max_iter=100, tol=1e-6)

    for n in G_dir.nodes():
        diff = abs(res_dir["scores"][n] - nx_scores[n])
        assert diff < 1e-5, f"Diff vs NetworkX on node {n} too large: {diff}"
    assert abs(res_dir["sum_scores"] - 1.0) < 1e-6, "Sum of scores must be 1.0"
    assert res_dir["is_converged"] is True, "Must be converged"
    print(f"    [OK] Skor cocok 100% dengan NetworkX (Max diff < 1e-5, Iterasi: {res_dir['iterations']}).")

    # -------------------------------------------------------------------------
    # UNIT TEST 5: DANGLING NODES (SIMPUL TANPA OUTGOING LINK)
    # -------------------------------------------------------------------------
    print("\n[UNIT 5] PENGUJIAN DANGLING NODES")
    # Node 2 dan 3 adalah dangling (out-degree = 0)
    G_dang = nx.DiGraph([(1, 2), (1, 3)])
    res_dang = calculate_pagerank(G_dang, damping_factor=0.85)
    nx_dang = nx.pagerank(G_dang, alpha=0.85)

    for n in G_dang.nodes():
        assert abs(res_dang["scores"][n] - nx_dang[n]) < 1e-5, f"Dangling score diff node {n}"
    assert abs(res_dang["sum_scores"] - 1.0) < 1e-6, "Sum of dangling graph must be 1.0"
    print("    [OK] Dangling nodes berhasil didistribusikan secara merata sesuai standar PageRank.")

    # -------------------------------------------------------------------------
    # UNIT TEST 6: GRAF DENGAN BEBERAPA KOMPONEN TERPISAH
    # -------------------------------------------------------------------------
    print("\n[UNIT 6] PENGUJIAN BEBERAPA KOMPONEN TERPISAH")
    # Komponen A: 1 <-> 2; Komponen B: 3 <-> 4
    G_disconn = nx.DiGraph([(1, 2), (2, 1), (3, 4), (4, 3)])
    res_disconn = calculate_pagerank(G_disconn, damping_factor=0.85)

    for n in [1, 2, 3, 4]:
        assert abs(res_disconn["scores"][n] - 0.25) < 1e-5, f"Symmetric disconnected component score check"
    assert abs(res_disconn["sum_scores"] - 1.0) < 1e-6, "Sum must be 1.0"
    print("    [OK] Graf dengan komponen terpisah dihitung konsisten dan simetris (masing-masing 0.25).")

    # -------------------------------------------------------------------------
    # UNIT TEST 7: JUMLAH SKOR PAGERANK SELALU MENDEKATI 1
    # -------------------------------------------------------------------------
    print("\n[UNIT 7] PENGUJIAN SYARAT STOKASTIK (SUM OF PAGERANK ~ 1.0)")
    for n_nodes in [5, 10, 20]:
        G_rand = nx.erdos_renyi_graph(n_nodes, 0.3, directed=True, seed=42)
        res_rand = calculate_pagerank(G_rand, damping_factor=0.85)
        total_s = sum(res_rand["scores"].values())
        assert abs(total_s - 1.0) < 1e-5, f"Sum of random graph N={n_nodes} must be ~1.0, got {total_s}"
    print("    [OK] Syarat stokastik terbukti terpenuhi pada berbagai ukuran dan densitas graf.")

    # -------------------------------------------------------------------------
    # UNIT TEST 8: PERANKINGAN BERDASARKAN SKOR
    # -------------------------------------------------------------------------
    print("\n[UNIT 8] PENGUJIAN PERANKINGAN BERDASARKAN SKOR")
    # Node 1 memiliki banyak incoming links (otoritas tertinggi)
    G_star = nx.DiGraph([(2, 1), (3, 1), (4, 1), (5, 1), (1, 2)])
    res_star = calculate_pagerank(G_star, damping_factor=0.85)
    ranked = res_star["ranked_list"]

    assert ranked[0]["page_id"] == 1, f"Node 1 must be rank #1, got {ranked[0]['page_id']}"
    assert ranked[0]["ranking_position"] == 1, "Top rank position must be 1"
    # Pastikan urutan skor menurun
    for i in range(len(ranked) - 1):
        assert ranked[i]["pagerank_score"] >= ranked[i + 1]["pagerank_score"], "Scores must be descending"
        assert ranked[i + 1]["ranking_position"] == ranked[i]["ranking_position"] + 1, "Ranks must be contiguous"
    print("    [OK] Halaman otoritas tertinggi berhasil menempati peringkat #1 dengan urutan menurun kontigu.")

    # -------------------------------------------------------------------------
    # UNIT TEST 9: PROSES KONVERGENSI & HISTORI
    # -------------------------------------------------------------------------
    print("\n[UNIT 9] PENGUJIAN PROSES KONVERGENSI & RIWAYAT PERUBAHAN")
    res_conv = calculate_pagerank(G_dir, damping_factor=0.85, max_iterations=100, tolerance=1e-6)
    assert res_conv["is_converged"] is True, "Must converge"
    assert res_conv["iterations"] > 0, "Must have iterations > 0"
    assert res_conv["delta"] < 1e-6, f"Final delta must be < 1e-6, got {res_conv['delta']}"
    assert len(res_conv["history"]) == res_conv["iterations"], "History length must match iteration count"
    # Delta harus cenderung menurun
    first_delta = res_conv["history"][0]["delta"]
    last_delta = res_conv["history"][-1]["delta"]
    assert last_delta < first_delta, "Delta must decrease over iterations"
    print(f"    [OK] Konvergensi tercapai pada iterasi ke-{res_conv['iterations']} (Delta akhir: {res_conv['delta']:.2e}).")

    # -------------------------------------------------------------------------
    # UNIT TEST 10: PARAMETER DAMPING FACTOR
    # -------------------------------------------------------------------------
    print("\n[UNIT 10] PENGUJIAN VARIASI DAMPING FACTOR")
    # Saat d mendekati 0, skor semakin mendekati seragam (1/N)
    res_d_low = calculate_pagerank(G_star, damping_factor=0.01)
    res_d_high = calculate_pagerank(G_star, damping_factor=0.95)

    diff_low = max(res_d_low["scores"].values()) - min(res_d_low["scores"].values())
    diff_high = max(res_d_high["scores"].values()) - min(res_d_high["scores"].values())
    assert diff_low < diff_high, "Lower damping factor should result in more uniform score distribution"

    # Validasi penolakan damping factor di luar range
    try:
        PageRankCalculator(damping_factor=1.5)
        assert False, "Damping factor > 1 must raise ValueError"
    except ValueError:
        pass
    try:
        PageRankCalculator(damping_factor=0.0)
        assert False, "Damping factor <= 0 must raise ValueError"
    except ValueError:
        pass
    print("    [OK] Karakteristik variasi damping factor dan validasi batas terbukti tepat.")

    # -------------------------------------------------------------------------
    # UNIT TEST 11: BATAS MAKSIMUM ITERASI
    # -------------------------------------------------------------------------
    print("\n[UNIT 11] PENGUJIAN BATAS MAKSIMUM ITERASI")
    # Batasi iterasi ke 2 (graf butuh ~20 iterasi untuk konvergen pada tol=1e-6)
    res_iter_limit = calculate_pagerank(G_dir, damping_factor=0.85, max_iterations=2, tolerance=1e-10)
    assert res_iter_limit["iterations"] == 2, f"Expected exactly 2 iterations, got {res_iter_limit['iterations']}"
    assert res_iter_limit["is_converged"] is False, "Should NOT have converged in 2 iterations"
    print("    [OK] Batas maksimum iterasi dipatuhi dengan akurat saat konvergensi belum tercapai.")

    # -------------------------------------------------------------------------
    # UNIT TEST 12: PENANGANAN KEGAGALAN KONVERGENSI (GRACEFUL HANDLING)
    # -------------------------------------------------------------------------
    print("\n[UNIT 12] PENGUJIAN PENANGANAN KEGAGALAN KONVERGENSI")
    calc_fail = PageRankCalculator(damping_factor=0.99, max_iterations=1, tolerance=1e-15)
    res_fail = calc_fail.calculate(G_dir)
    assert res_fail["is_converged"] is False, "Status must be is_converged=False"
    assert res_fail["iterations"] == 1, "Must report 1 iteration"
    assert len(res_fail["scores"]) == 3, "Scores must still be generated even if not converged"
    print("    [OK] Kegagalan konvergensi ditangani secara elegan tanpa exception crash.")

    # -------------------------------------------------------------------------
    # INTEGRATION TESTS DENGAN DATABASE DAN FLASK APPLICATION
    # -------------------------------------------------------------------------
    print("\n" + "-" * 70)
    print("       PENGUJIAN INTEGRASI DATABASE & ROUTE (TAHAP 6)")
    print("-" * 70)

    app = create_app()
    with app.app_context():
        # Setup sesi uji terisolasi
        test_session_id = None
        try:
            # 1. Buat CrawlSession uji
            test_sess = CrawlSession(
                start_url="https://trunojoyo.ac.id/test-pagerank",
                max_pages=5,
                total_discovered=3,
                total_crawled=3,
                total_failed=0,
                status="completed",
                started_at=datetime.now(),
                finished_at=datetime.now(),
            )
            db.session.add(test_sess)
            db.session.flush()
            test_session_id = test_sess.id

            # 2. Tambah 3 Halaman sukses
            p1 = Page(
                session_id=test_session_id,
                url="https://trunojoyo.ac.id/p1",
                url_hash="hash_p1",
                domain="trunojoyo.ac.id",
                title="Halaman 1 (Beranda)",
                crawl_status="success",
                status_code=200,
            )
            p2 = Page(
                session_id=test_session_id,
                url="https://trunojoyo.ac.id/p2",
                url_hash="hash_p2",
                domain="trunojoyo.ac.id",
                title="Halaman 2 (Profil)",
                crawl_status="success",
                status_code=200,
            )
            p3 = Page(
                session_id=test_session_id,
                url="https://trunojoyo.ac.id/p3",
                url_hash="hash_p3",
                domain="trunojoyo.ac.id",
                title="Halaman 3 (Fakultas)",
                crawl_status="success",
                status_code=200,
            )
            db.session.add_all([p1, p2, p3])
            db.session.flush()

            # 3. Tambah Relasi Hyperlink: p1 -> p2, p1 -> p3, p2 -> p3, p3 -> p1
            l1 = Link(session_id=test_session_id, source_page_id=p1.id, target_url=p2.url, target_url_hash="hash_p2", target_page_id=p2.id)
            l2 = Link(session_id=test_session_id, source_page_id=p1.id, target_url=p3.url, target_url_hash="hash_p3", target_page_id=p3.id)
            l3 = Link(session_id=test_session_id, source_page_id=p2.id, target_url=p3.url, target_url_hash="hash_p3", target_page_id=p3.id)
            l4 = Link(session_id=test_session_id, source_page_id=p3.id, target_url=p1.url, target_url_hash="hash_p1", target_page_id=p1.id)
            db.session.add_all([l1, l2, l3, l4])
            db.session.commit()
            print(f"\n[INT 1] SETUP SESI UJI TERISOLASI BERHASIL: Session #{test_session_id} (3 Halaman, 4 Links)")

            # -------------------------------------------------------------
            # INTEGRATION TEST 2: PERHITUNGAN & PENYIMPANAN KE MYSQL
            # -------------------------------------------------------------
            calc_save = PageRankService.calculate_and_save(
                session_id=test_session_id,
                damping_factor=0.85,
                max_iterations=100,
                tolerance=1e-6,
            )
            assert calc_save["total_saved"] == 3, f"Expected 3 saved records, got {calc_save['total_saved']}"

            # Verifikasi baris di tabel pagerank_results
            saved_rows = PageRankResult.query.filter_by(session_id=test_session_id).order_by(PageRankResult.ranking_position.asc()).all()
            assert len(saved_rows) == 3, f"Expected 3 rows in MySQL, got {len(saved_rows)}"
            assert saved_rows[0].ranking_position == 1, "First row must have ranking_position 1"
            assert saved_rows[1].ranking_position == 2, "Second row must have ranking_position 2"
            assert saved_rows[2].ranking_position == 3, "Third row must have ranking_position 3"
            assert saved_rows[0].pagerank_score >= saved_rows[1].pagerank_score >= saved_rows[2].pagerank_score, "Scores must be descending"
            print("    [OK] Skor PageRank berhasil disimpan ke MySQL dengan ranking_position 1..3 terurut menurun.")

            # -------------------------------------------------------------
            # INTEGRATION TEST 3: PENGHITUNGAN ULANG PADA SESI YANG SAMA
            # -------------------------------------------------------------
            # Hitung ulang dengan damping factor 0.90
            calc_save_re = PageRankService.calculate_and_save(
                session_id=test_session_id,
                damping_factor=0.90,
                max_iterations=100,
                tolerance=1e-6,
            )
            # Pastikan tidak terjadi duplikasi baris
            saved_rows_re = PageRankResult.query.filter_by(session_id=test_session_id).all()
            assert len(saved_rows_re) == 3, f"Expected still exactly 3 rows after recalculation, got {len(saved_rows_re)}"
            assert saved_rows_re[0].damping_factor == 0.90, "Damping factor should be updated to 0.90"
            print("    [OK] Penghitungan ulang pada sesi yang sama berjalan idempoten tanpa duplikasi data.")

            # -------------------------------------------------------------
            # INTEGRATION TEST 4: ISOLASI HASIL ANTAR-SESSION
            # -------------------------------------------------------------
            # Buat sesi B terpisah
            sess_b = CrawlSession(
                start_url="https://trunojoyo.ac.id/sess-b",
                max_pages=2,
                total_crawled=1,
                status="completed",
            )
            db.session.add(sess_b)
            db.session.flush()
            p_b = Page(session_id=sess_b.id, url="https://trunojoyo.ac.id/b1", url_hash="hash_b1", domain="trunojoyo.ac.id", crawl_status="success")
            db.session.add(p_b)
            db.session.commit()

            PageRankService.calculate_and_save(session_id=sess_b.id)
            # Pastikan sesi A tetap memiliki 3 baris dan sesi B memiliki 1 baris
            count_a = PageRankResult.query.filter_by(session_id=test_session_id).count()
            count_b = PageRankResult.query.filter_by(session_id=sess_b.id).count()
            assert count_a == 3, f"Session A count altered: {count_a}"
            assert count_b == 1, f"Session B count altered: {count_b}"
            print("    [OK] Isolasi data antarsesi terjamin 100% (Sesi A dan Sesi B tidak saling mempengaruhi).")

            # -------------------------------------------------------------
            # INTEGRATION TEST 5: SESI TANPA HALAMAN SUKSES
            # -------------------------------------------------------------
            sess_empty = CrawlSession(
                start_url="https://trunojoyo.ac.id/empty-sess",
                max_pages=5,
                total_crawled=0,
                status="completed",
            )
            db.session.add(sess_empty)
            db.session.commit()
            try:
                PageRankService.calculate_and_save(session_id=sess_empty.id)
                assert False, "Should raise ValueError for session without pages"
            except ValueError as ve:
                assert "tidak memiliki halaman" in str(ve)
            print("    [OK] Sesi tanpa halaman sukses ditolak secara aman dengan pesan informatif.")

            # -------------------------------------------------------------
            # INTEGRATION TEST 6: PENGUJIAN ROUTE HTTP FLASK
            # -------------------------------------------------------------
            client = app.test_client()

            # 6A. GET /pagerank
            res_get_pr = client.get(f"/pagerank?session_id={test_session_id}")
            assert res_get_pr.status_code == 200, f"GET /pagerank status {res_get_pr.status_code}"
            assert "PageRank Analysis" in res_get_pr.text, "Response must contain 'PageRank Analysis'"
            assert "Halaman 1 (Beranda)" in res_get_pr.text, "Response must display calculated pages"
            print("    [OK] GET /pagerank -> 200 OK & Halaman analisis PageRank dirender dengan data aktual.")

            # 6B. GET /pagerank JSON API
            res_json_pr = client.get(f"/pagerank?session_id={test_session_id}&format=json")
            assert res_json_pr.status_code == 200, "JSON API status 200"
            data_pr = res_json_pr.get_json()
            assert data_pr["total_results"] == 3, "JSON returns 3 results"
            assert data_pr["results"][0]["ranking"] == 1, "First rank in JSON is 1"
            print("    [OK] GET /pagerank?format=json -> 200 OK & Data terverifikasi via API.")

            # 6C. POST /pagerank/calculate Form Submit
            res_post_pr = client.post(
                "/pagerank/calculate",
                data={
                    "session_id": test_session_id,
                    "damping_factor": "0.85",
                    "max_iterations": "100",
                    "tolerance": "0.000001",
                },
                follow_redirects=True,
            )
            assert res_post_pr.status_code == 200, f"POST /pagerank/calculate status {res_post_pr.status_code}"
            assert "berhasil disimpan" in res_post_pr.text, "Flash success message displayed"
            print("    [OK] POST /pagerank/calculate -> Form diproses, dihitung, disimpan, dan diredirect.")

            # 6D. GET /top-ranking dan /pagerank/top10
            res_top10_a = client.get(f"/top-ranking?session_id={test_session_id}")
            res_top10_b = client.get(f"/pagerank/top10?session_id={test_session_id}")
            assert res_top10_a.status_code == 200, "GET /top-ranking status 200"
            assert res_top10_b.status_code == 200, "GET /pagerank/top10 status 200"
            assert "Top 10 Ranking" in res_top10_a.text, "Top 10 text displayed"
            assert "Halaman 1 (Beranda)" in res_top10_a.text, "Page displayed in Top 10"
            print("    [OK] GET /top-ranking & GET /pagerank/top10 -> 200 OK & Leaderboard dirender.")

            # 6E. GET /pagerank/export.csv & /pagerank/top10/export.csv
            res_csv_full = client.get(f"/pagerank/export.csv?session_id={test_session_id}")
            res_csv_top10 = client.get(f"/pagerank/top10/export.csv?session_id={test_session_id}")
            assert res_csv_full.status_code == 200, "Full CSV export 200"
            assert "text/csv" in res_csv_full.content_type, "Content-Type text/csv"
            assert "Ranking,Page ID,URL" in res_csv_full.text, "CSV header present"
            assert res_csv_top10.status_code == 200, "Top 10 CSV export 200"
            print("    [OK] Ekspor CSV PageRank dan Top 10 menghasilkan file CSV yang valid.")

            # 6F. GET /download page check
            res_dl = client.get(f"/download?session_id={test_session_id}")
            assert res_dl.status_code == 200, "Download page 200"
            assert "Hasil Lengkap PageRank" in res_dl.text, "Download card present"
            print("    [OK] GET /download -> 200 OK & Opsi unduhan PageRank terintegrasi.")

        finally:
            # Bersihkan data sesi uji
            if test_session_id:
                try:
                    PageRankResult.query.filter_by(session_id=test_session_id).delete()
                    Link.query.filter_by(session_id=test_session_id).delete()
                    Page.query.filter_by(session_id=test_session_id).delete()
                    db.session.query(CrawlSession).filter(CrawlSession.id == test_session_id).delete()
                    if 'sess_b' in locals() and sess_b.id:
                        PageRankResult.query.filter_by(session_id=sess_b.id).delete()
                        Page.query.filter_by(session_id=sess_b.id).delete()
                        db.session.query(CrawlSession).filter(CrawlSession.id == sess_b.id).delete()
                    if 'sess_empty' in locals() and sess_empty.id:
                        db.session.query(CrawlSession).filter(CrawlSession.id == sess_empty.id).delete()
                    db.session.commit()
                    print("\n[CLEANUP] Data sesi uji dibersihkan secara tuntas dari database.")
                except Exception as e:
                    db.session.rollback()
                    print(f"\n[CLEANUP WARNING] {e}")

    print("\n" + "=" * 70)
    print("       SEMUA PENGUJIAN TAHAP 6 BERHASIL (100% PASS)")
    print("=" * 70)
    return all_passed


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
