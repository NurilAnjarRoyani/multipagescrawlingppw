import sys
import io
import networkx as nx
import numpy as np
import pandas as pd
from app import create_app
from app.extensions import db
from app.graph.adjacency_matrix import (
    build_adjacency_matrix,
    get_matrix_display_data,
)
from app.graph.graph_builder import (
    build_graph_from_session,
    calculate_graph_stats,
)
from app.graph.graph_visualization import prepare_graph_visualization_data
from app.models import CrawlSession, Link, Page


def run_tests():
    print("=" * 65)
    print("       PENGUJIAN SISTEM GRAF & ADJACENCY MATRIX (TAHAP 4)")
    print("=" * 65)

    all_passed = True

    # -------------------------------------------------------------
    # 1. Graf Kosong
    # -------------------------------------------------------------
    print("\n[1] PENGUJIAN GRAF KOSONG")
    G_empty = nx.DiGraph()
    stats_empty = calculate_graph_stats(G_empty)
    m_empty, nodes_empty, map_empty, df_empty = build_adjacency_matrix(G_empty)
    vis_empty = prepare_graph_visualization_data(G_empty)

    assert stats_empty["total_nodes"] == 0, "Empty graph nodes must be 0"
    assert stats_empty["total_edges"] == 0, "Empty graph edges must be 0"
    assert m_empty.shape == (0, 0), "Empty matrix shape must be (0, 0)"
    assert len(nodes_empty) == 0, "Empty node list must be empty"
    assert df_empty.empty, "Empty DataFrame must be empty"
    assert vis_empty["total_nodes"] == 0, "Empty vis nodes must be 0"
    print("    [OK] Graf kosong ditangani dengan benar (shape (0, 0), stats = 0).")

    # -------------------------------------------------------------
    # 2. Graf Satu Node (Isolated)
    # -------------------------------------------------------------
    print("\n[2] PENGUJIAN GRAF SATU NODE")
    G_single = nx.DiGraph()
    G_single.add_node(10, url="https://example.com/single")
    stats_single = calculate_graph_stats(G_single)
    m_single, nodes_single, map_single, df_single = build_adjacency_matrix(G_single)

    assert stats_single["total_nodes"] == 1, "Single node graph node count"
    assert stats_single["total_edges"] == 0, "Single node graph edge count"
    assert stats_single["isolated_nodes"] == 1, "Single node must be isolated"
    assert m_single.shape == (1, 1), "Matrix shape must be (1, 1)"
    assert m_single[0, 0] == 0, "No self-loop, must be 0"
    print("    [OK] Graf satu node terisolasi terverifikasi (1x1 matrix = [[0]]).")

    # -------------------------------------------------------------
    # 3. Directed Graph Contoh dari Prompt: A, B, C, D (1, 2, 3, 4)
    # Edges: A->B, A->C, B->C, C->A
    # -------------------------------------------------------------
    print("\n[3] PENGUJIAN DIRECTED GRAPH & ADJACENCY MATRIX (CONTOH PROMPT)")
    G_prompt = nx.DiGraph()
    G_prompt.add_nodes_from([1, 2, 3, 4])
    G_prompt.add_edges_from([(1, 2), (1, 3), (2, 3), (3, 1)])
    stats_prompt = calculate_graph_stats(G_prompt)
    m_prompt, nodes_prompt, map_prompt, df_prompt = build_adjacency_matrix(G_prompt)

    # Matrix expected:
    # A B C D (1 2 3 4)
    # A: 0 1 1 0
    # B: 0 0 1 0
    # C: 1 0 0 0
    # D: 0 0 0 0
    expected_m = np.array([
        [0, 1, 1, 0],
        [0, 0, 1, 0],
        [1, 0, 0, 0],
        [0, 0, 0, 0],
    ], dtype=int)

    assert np.array_equal(m_prompt, expected_m), f"Adjacency matrix mismatch! Got:\n{m_prompt}"
    print("    [OK] Adjacency matrix biner 4x4 cocok 100% dengan contoh master prompt:")
    print(f"         {m_prompt[0]}\n         {m_prompt[1]}\n         {m_prompt[2]}\n         {m_prompt[3]}")

    # -------------------------------------------------------------
    # 4. Asimetri Directed Graph (Non-symmetric)
    # -------------------------------------------------------------
    print("\n[4] PENGUJIAN ASIMETRI GRAF BERARAH")
    is_symmetric = np.array_equal(m_prompt, m_prompt.T)
    assert not is_symmetric, "Directed adjacency matrix must not be symmetric!"
    # Edge 1 -> 2 exists (m[0, 1] == 1), but 2 -> 1 does not (m[1, 0] == 0)
    assert m_prompt[0, 1] == 1 and m_prompt[1, 0] == 0
    print("    [OK] Terkonfirmasi: Matriks tidak simetris (1->2 bernilai 1, 2->1 bernilai 0).")

    # -------------------------------------------------------------
    # 5. Edge Dua Arah (Bidirectional) & Self-Loop
    # -------------------------------------------------------------
    print("\n[5] PENGUJIAN EDGE DUA ARAH & SELF-LOOP")
    G_bidi = nx.DiGraph()
    G_bidi.add_nodes_from([1, 2])
    G_bidi.add_edge(1, 2)
    G_bidi.add_edge(2, 1)  # bidirectional
    G_bidi.add_edge(1, 1)  # self-loop
    m_bidi, _, _, _ = build_adjacency_matrix(G_bidi)

    assert m_bidi[0, 1] == 1 and m_bidi[1, 0] == 1, "Bidirectional edges must both be 1"
    assert m_bidi[0, 0] == 1, "Self-loop on node 1 must be diagonal 1"
    assert m_bidi[1, 1] == 0, "Node 2 has no self-loop, must be diagonal 0"
    print("    [OK] Bidirectional (1->2 & 2->1) dan self-loop (1->1) terverifikasi benar.")

    # -------------------------------------------------------------
    # 6. Deduplikasi Edge
    # -------------------------------------------------------------
    print("\n[6] PENGUJIAN DEDUPLIKASI EDGE")
    G_dedup = nx.DiGraph()
    G_dedup.add_node(1)
    G_dedup.add_node(2)
    G_dedup.add_edge(1, 2)
    G_dedup.add_edge(1, 2)  # Duplicate edge
    assert G_dedup.number_of_edges() == 1, "DiGraph must collapse duplicate edges to 1"
    m_dedup, _, _, _ = build_adjacency_matrix(G_dedup)
    assert m_dedup[0, 1] == 1, "Edge value must remain 1"
    print("    [OK] Deduplikasi edge: 2 kali penambahan (1->2) menghasilkan tepat 1 edge.")

    # -------------------------------------------------------------
    # 7. Statistik Derajat (In-Degree, Out-Degree, Average Degree)
    # -------------------------------------------------------------
    print("\n[7] PENGUJIAN STATISTIK DERAJAT GRAF")
    # For G_prompt:
    # Nodes: 1 (out=2, in=1), 2 (out=1, in=1), 3 (out=1, in=2), 4 (out=0, in=0 isolated)
    # Total nodes = 4, Total edges = 4
    # In-degree 0 nodes = 1 (node 4)
    # Out-degree 0 nodes = 1 (node 4)
    # Isolated nodes = 1 (node 4)
    # Average in-degree = 4 / 4 = 1.0
    # Average out-degree = 4 / 4 = 1.0
    # Average degree = (2 * 4) / 4 = 2.0
    assert stats_prompt["total_nodes"] == 4
    assert stats_prompt["total_edges"] == 4
    assert stats_prompt["isolated_nodes"] == 1
    assert stats_prompt["nodes_in_degree_zero"] == 1
    assert stats_prompt["nodes_out_degree_zero"] == 1
    assert abs(stats_prompt["avg_in_degree"] - 1.0) < 1e-6
    assert abs(stats_prompt["avg_out_degree"] - 1.0) < 1e-6
    assert abs(stats_prompt["avg_degree"] - 2.0) < 1e-6
    print(f"    [OK] In-Degree Rata-rata  : {stats_prompt['avg_in_degree']:.2f}")
    print(f"    [OK] Out-Degree Rata-rata : {stats_prompt['avg_out_degree']:.2f}")
    print(f"    [OK] Degree Total Rata-rata: {stats_prompt['avg_degree']:.2f} (sesuai formula (2*E)/N)")
    print(f"    [OK] Node Terisolasi     : {stats_prompt['isolated_nodes']}")

    # -------------------------------------------------------------
    # 8. Pandas DataFrame & Mapping
    # -------------------------------------------------------------
    print("\n[8] PENGUJIAN PANDAS DATAFRAME & MAPPING INDEKS")
    assert isinstance(df_prompt, pd.DataFrame), "Must return Pandas DataFrame"
    assert df_prompt.shape == (4, 4), f"DataFrame shape must be (4, 4), got {df_prompt.shape}"
    assert list(df_prompt.index) == list(df_prompt.columns), "Index and columns must be identical"
    csv_str = df_prompt.to_csv()
    assert len(csv_str) > 0, "DataFrame to_csv must produce non-empty CSV string"
    print(f"    [OK] DataFrame N x N valid. Ekspor CSV string: {len(csv_str)} bytes.")

    # -------------------------------------------------------------
    # 9. Isolasi Antar-Sesi di Database MySQL
    # -------------------------------------------------------------
    print("\n[9] PENGUJIAN DATABASE & ISOLASI ANTAR-SESI")
    app = create_app()
    with app.app_context():
        # Buat sesi A
        session_a = CrawlSession(start_url="https://site-a.com/", max_pages=10, status="completed")
        db.session.add(session_a)
        db.session.flush()

        # Buat sesi B
        session_b = CrawlSession(start_url="https://site-b.com/", max_pages=10, status="completed")
        db.session.add(session_b)
        db.session.flush()

        # Halaman untuk Sesi A
        pa1 = Page(session_id=session_a.id, url="https://site-a.com/1", url_hash="ha1"*21+"a", domain="site-a.com", crawl_status="success")
        pa2 = Page(session_id=session_a.id, url="https://site-a.com/2", url_hash="ha2"*21+"a", domain="site-a.com", crawl_status="success")
        db.session.add_all([pa1, pa2])
        db.session.flush()

        # Link untuk Sesi A: pa1 -> pa2
        la = Link(session_id=session_a.id, source_page_id=pa1.id, target_url=pa2.url, target_url_hash=pa2.url_hash, target_page_id=pa2.id)
        db.session.add(la)

        # Halaman untuk Sesi B: pb1 (isolated, no link)
        pb1 = Page(session_id=session_b.id, url="https://site-b.com/1", url_hash="hb1"*21+"b", domain="site-b.com", crawl_status="success")
        db.session.add(pb1)
        db.session.commit()

        # Bangun graf Sesi A
        GA, statsA = build_graph_from_session(session_a.id)
        assert GA.number_of_nodes() == 2, f"Session A nodes must be 2, got {GA.number_of_nodes()}"
        assert GA.number_of_edges() == 1, f"Session A edges must be 1, got {GA.number_of_edges()}"

        # Bangun graf Sesi B
        GB, statsB = build_graph_from_session(session_b.id)
        assert GB.number_of_nodes() == 1, f"Session B nodes must be 1, got {GB.number_of_nodes()}"
        assert GB.number_of_edges() == 0, f"Session B edges must be 0, got {GB.number_of_edges()}"

        print(f"    [OK] Sesi A #{session_a.id}: {statsA['total_nodes']} nodes, {statsA['total_edges']} edges.")
        print(f"    [OK] Sesi B #{session_b.id}: {statsB['total_nodes']} nodes, {statsB['total_edges']} edges.")
        print("    [OK] Terbukti: Data antarsesi terisolasi sempurna tanpa percampuran.")

        # Test Graph Visualization Data Structure
        vis_A = prepare_graph_visualization_data(GA)
        assert len(vis_A["nodes"]) == 2
        assert len(vis_A["edges"]) == 1
        assert pa1.id in vis_A["links_detail_map"]
        assert len(vis_A["links_detail_map"][pa1.id]["outgoing"]) == 1
        assert len(vis_A["links_detail_map"][pa2.id]["incoming"]) == 1
        print("    [OK] Struktur data visualisasi Vis.js & detail map incoming/outgoing terverifikasi.")

    # -------------------------------------------------------------
    # 10. Pengujian Endpoint Route Flask (HTTP GET & CSV Export)
    # -------------------------------------------------------------
    print("\n[10] PENGUJIAN ENDPOINT ROUTE GRAF & EKSPOR CSV")
    client = app.test_client()

    # GET /graph (Default session)
    res_graph = client.get("/graph")
    assert res_graph.status_code == 200, f"/graph failed with {res_graph.status_code}"
    assert "Graph Visualization" in res_graph.text
    print("    [OK] GET /graph                        [Status: 200]")

    # GET /graph?session_id=...
    res_graph_sess = client.get(f"/graph?session_id={session_a.id}")
    assert res_graph_sess.status_code == 200
    print(f"    [OK] GET /graph?session_id={session_a.id}          [Status: 200]")

    # GET /graph/adjacency-matrix
    res_matrix = client.get("/graph/adjacency-matrix")
    assert res_matrix.status_code == 200
    assert "Adjacency Matrix" in res_matrix.text
    print("    [OK] GET /graph/adjacency-matrix        [Status: 200]")

    # GET /adjacency-matrix (Alias)
    res_matrix_alias = client.get("/adjacency-matrix")
    assert res_matrix_alias.status_code == 200
    print("    [OK] GET /adjacency-matrix (Alias)     [Status: 200]")

    # GET /graph/adjacency-matrix/export?session_id=...
    res_export = client.get(f"/graph/adjacency-matrix/export?session_id={session_a.id}")
    assert res_export.status_code == 200, f"Export CSV failed with {res_export.status_code}"
    assert res_export.headers.get("Content-Type") == "text/csv; charset=utf-8"
    assert f"adjacency_matrix_session_{session_a.id}.csv" in res_export.headers.get("Content-Disposition", "")
    assert len(res_export.data) > 0, "Exported CSV must not be empty"
    print(f"    [OK] GET /graph/adjacency-matrix/export [Status: 200, Content-Type: text/csv, Size: {len(res_export.data)} bytes]")

    print("\n" + "=" * 65)
    print("     HASIL: SEMUA PENGUJIAN TAHAP 4 BERHASIL (100% PASS)")
    print("=" * 65)

    return all_passed


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
