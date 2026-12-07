import sys
import networkx as nx
import numpy as np
from app import create_app
from app.extensions import db
from app.graph.graph_analysis import GraphAnalysis
from app.graph.graph_builder import build_graph_from_session
from app.models import CrawlSession, Page, Link


def run_tests():
    print("=" * 70)
    print("       PENGUJIAN SISTEM ANALISIS PROPERTI GRAF & METRIK (TAHAP 5)")
    print("=" * 70)

    all_passed = True

    # -------------------------------------------------------------------------
    # 1. PENGUJIAN GRAF KOSONG (EMPTY GRAPH)
    # -------------------------------------------------------------------------
    print("\n[1] PENGUJIAN GRAF KOSONG")
    G_empty = nx.DiGraph()
    analyzer_empty = GraphAnalysis(G_empty)
    full_empty = analyzer_empty.get_full_analysis()

    assert full_empty["total_nodes"] == 0, "Empty graph total_nodes must be 0"
    assert full_empty["total_edges"] == 0, "Empty graph total_edges must be 0"
    assert full_empty["isolated_nodes"] == 0, "Empty graph isolated_nodes must be 0"
    assert full_empty["avg_in_degree"] == 0.0, "Empty graph avg_in_degree must be 0.0"
    assert full_empty["avg_out_degree"] == 0.0, "Empty graph avg_out_degree must be 0.0"
    assert full_empty["avg_total_degree"] == 0.0, "Empty graph avg_total_degree must be 0.0"
    assert full_empty["density"] == 0.0, "Empty graph density must be 0.0"
    assert full_empty["avg_clustering"] == 0.0, "Empty graph avg_clustering must be 0.0"
    assert full_empty["scc"]["is_strongly_connected"] is False, "Empty graph is not strongly connected"
    assert full_empty["scc"]["num_scc"] == 0, "Empty graph num_scc must be 0"
    assert full_empty["scc"]["avg_shortest_path"] is None, "Empty graph avg_shortest_path must be None"
    assert len(full_empty["node_table"]) == 0, "Empty graph node_table must be empty"
    print("    [OK] Graf kosong ditangani dengan benar tanpa crash/division by zero.")

    # -------------------------------------------------------------------------
    # 2. PENGUJIAN GRAF SATU NODE (ISOLATED SINGLE NODE)
    # -------------------------------------------------------------------------
    print("\n[2] PENGUJIAN GRAF SATU NODE (TERISOLASI)")
    G_single = nx.DiGraph()
    G_single.add_node(101, url="https://example.com/one", title="One", domain="example.com", depth=0)
    analyzer_single = GraphAnalysis(G_single)
    full_single = analyzer_single.get_full_analysis()

    assert full_single["total_nodes"] == 1, "Single node total_nodes must be 1"
    assert full_single["total_edges"] == 0, "Single node total_edges must be 0"
    assert full_single["isolated_nodes"] == 1, "Single node isolated_nodes must be 1"
    assert full_single["density"] == 0.0, "Single node density must be 0.0"
    assert full_single["avg_clustering"] == 0.0, "Single node clustering must be 0.0"
    assert full_single["scc"]["num_scc"] == 1, "Single node has 1 SCC"
    assert full_single["scc"]["is_strongly_connected"] is True, "Single node DiGraph is trivially strongly connected"
    assert full_single["scc"]["avg_shortest_path"] is None, "Single node has no paths between distinct pairs"
    assert len(full_single["node_table"]) == 1, "node_table must have 1 row"
    assert full_single["node_table"][0]["page_id"] == 101, "node_table page_id must match"
    print("    [OK] Graf satu node terverifikasi (isolated = 1, density = 0.0, path = None).")

    # -------------------------------------------------------------------------
    # 3. PENGUJIAN GRAF TANPA EDGE (MULTIPLE ISOLATED NODES)
    # -------------------------------------------------------------------------
    print("\n[3] PENGUJIAN GRAF BEBERAPA NODE TANPA EDGE")
    G_no_edges = nx.DiGraph()
    for i in range(1, 5):
        G_no_edges.add_node(i, url=f"https://example.com/{i}", title=f"Page {i}", domain="example.com", depth=1)
    analyzer_no_edges = GraphAnalysis(G_no_edges)
    full_no_edges = analyzer_no_edges.get_full_analysis()

    assert full_no_edges["total_nodes"] == 4, "Must have 4 nodes"
    assert full_no_edges["total_edges"] == 0, "Must have 0 edges"
    assert full_no_edges["isolated_nodes"] == 4, "All 4 nodes must be isolated"
    assert full_no_edges["density"] == 0.0, "Density must be 0.0"
    assert full_no_edges["scc"]["num_scc"] == 4, "Must have 4 SCCs (each isolated node is its own SCC)"
    assert full_no_edges["scc"]["is_strongly_connected"] is False, "Disconnected graph is not strongly connected"
    assert full_no_edges["scc"]["largest_scc_size"] == 1, "Largest SCC size is 1"
    assert full_no_edges["scc"]["avg_shortest_path"] is None, "Path length is None when SCC size <= 1"
    print("    [OK] Graf tanpa edge terverifikasi (4 isolated nodes, 4 SCCs, 0.0 density).")

    # -------------------------------------------------------------------------
    # 4. PENGUJIAN DISTRIBUSI DERAJAT (IN, OUT, TOTAL) & RATA-RATA
    # Struktur Graf Contoh:
    # 1 -> 2
    # 1 -> 3
    # 2 -> 3
    # 3 -> 1
    # 4 (terisolasi)
    # Derajat In:
    # Node 1: in=1
    # Node 2: in=1
    # Node 3: in=2
    # Node 4: in=0
    # In-degree counts: {0: 1, 1: 2, 2: 1}
    # Derajat Out:
    # Node 1: out=2
    # Node 2: out=1
    # Node 3: out=1
    # Node 4: out=0
    # Out-degree counts: {0: 1, 1: 2, 2: 1}
    # Total Degree (in + out):
    # Node 1: 1 + 2 = 3
    # Node 2: 1 + 1 = 2
    # Node 3: 2 + 1 = 3
    # Node 4: 0 + 0 = 0
    # Total degree counts: {0: 1, 2: 1, 3: 2}
    # -------------------------------------------------------------------------
    print("\n[4] PENGUJIAN DISTRIBUSI DERAJAT (IN, OUT, TOTAL DEGREE)")
    G_dist = nx.DiGraph()
    for i in range(1, 5):
        G_dist.add_node(i, url=f"https://example.com/p{i}", title=f"P{i}", domain="example.com", depth=0)
    G_dist.add_edges_from([(1, 2), (1, 3), (2, 3), (3, 1)])

    analyzer_dist = GraphAnalysis(G_dist)
    dist_in = analyzer_dist.get_degree_distribution("in")
    dist_out = analyzer_dist.get_degree_distribution("out")
    dist_total = analyzer_dist.get_degree_distribution("total")

    # In-Degree Check
    assert dist_in["labels"] == [0, 1, 2], f"In labels expected [0, 1, 2], got {dist_in['labels']}"
    assert dist_in["frequencies"] == [1, 2, 1], f"In frequencies expected [1, 2, 1], got {dist_in['frequencies']}"
    assert sum(dist_in["frequencies"]) == 4, "Sum of in-frequencies must equal total nodes"
    assert dist_in["percentages"] == [25.0, 50.0, 25.0], "In percentages check"

    # Out-Degree Check
    assert dist_out["labels"] == [0, 1, 2], f"Out labels expected [0, 1, 2], got {dist_out['labels']}"
    assert dist_out["frequencies"] == [1, 2, 1], f"Out frequencies expected [1, 2, 1], got {dist_out['frequencies']}"
    assert sum(dist_out["frequencies"]) == 4, "Sum of out-frequencies must equal total nodes"

    # Total Degree Check
    assert dist_total["labels"] == [0, 2, 3], f"Total labels expected [0, 2, 3], got {dist_total['labels']}"
    assert dist_total["frequencies"] == [1, 1, 2], f"Total frequencies expected [1, 1, 2], got {dist_total['frequencies']}"
    assert dist_total["percentages"] == [25.0, 25.0, 50.0], "Total percentages check"

    # Average Degrees Check
    # E = 4, N = 4
    # Avg In = 4 / 4 = 1.0
    # Avg Out = 4 / 4 = 1.0
    # Avg Total = 2 * 4 / 4 = 2.0
    avg_degs = analyzer_dist.get_average_degrees()
    assert avg_degs["avg_in_degree"] == 1.0, "Avg in-degree must be 1.0"
    assert avg_degs["avg_out_degree"] == 1.0, "Avg out-degree must be 1.0"
    assert avg_degs["avg_total_degree"] == 2.0, "Avg total degree must be 2.0"
    print("    [OK] Distribusi in-degree, out-degree, total-degree, serta rata-rata derajat 100% akurat.")

    # -------------------------------------------------------------------------
    # 5. PENGUJIAN KOEFISIEN CLUSTERING
    # Graf Terarah Lengkap (Complete DiGraph K3):
    # 1 -> 2, 2 -> 1, 1 -> 3, 3 -> 1, 2 -> 3, 3 -> 2
    # Setiap pasang tetangga memiliki semua koneksi berarah -> clustering = 1.0
    # -------------------------------------------------------------------------
    print("\n[5] PENGUJIAN KOEFISIEN CLUSTERING (DIRECTED)")
    G_clique = nx.DiGraph()
    G_clique.add_nodes_from([1, 2, 3])
    G_clique.add_edges_from([(1, 2), (2, 1), (1, 3), (3, 1), (2, 3), (3, 2)])
    analyzer_clique = GraphAnalysis(G_clique)
    avg_c, dict_c, top_c = analyzer_clique.get_clustering_coefficients()

    assert avg_c == 1.0, f"Complete directed graph clustering must be 1.0, got {avg_c}"
    for nid in [1, 2, 3]:
        assert dict_c[nid] == 1.0, f"Node {nid} clustering must be 1.0"
    assert len(top_c) == 3, "Top clustering list must have 3 entries"
    print("    [OK] Koefisien clustering graf berarah terverifikasi (K3 directed = 1.0).")

    # -------------------------------------------------------------------------
    # 6. PENGUJIAN STRONGLY CONNECTED COMPONENTS (SCC) & SHORTEST PATH
    # Kasus A: Graf Siklus Berarah Penuh (1 -> 2 -> 3 -> 1)
    # - is_strongly_connected: True
    # - num_scc: 1
    # - largest_scc_size: 3 (100%)
    # - lintasan terpendek:
    #   d(1,2)=1, d(1,3)=2
    #   d(2,3)=1, d(2,1)=2
    #   d(3,1)=1, d(3,2)=2
    #   Total jarak = 9. Jumlah pasangan berarah = 3 * 2 = 6. Avg shortest path = 9/6 = 1.5
    # -------------------------------------------------------------------------
    print("\n[6] PENGUJIAN SCC & LINTASAN TERPENDEK (GRAF SIKLUS)")
    G_cycle = nx.DiGraph()
    G_cycle.add_nodes_from([1, 2, 3])
    G_cycle.add_edges_from([(1, 2), (2, 3), (3, 1)])
    analyzer_cycle = GraphAnalysis(G_cycle)
    scc_cycle = analyzer_cycle.get_scc_and_shortest_path()

    assert scc_cycle["is_strongly_connected"] is True, "Cycle graph must be strongly connected"
    assert scc_cycle["num_scc"] == 1, "Must have exactly 1 SCC"
    assert scc_cycle["largest_scc_size"] == 3, "Largest SCC size must be 3"
    assert scc_cycle["largest_scc_pct"] == 100.0, "Largest SCC pct must be 100%"
    assert scc_cycle["avg_shortest_path"] == 1.5, f"Avg shortest path expected 1.5, got {scc_cycle['avg_shortest_path']}"
    print("    [OK] Siklus berarah terverifikasi (strongly connected = True, avg shortest path = 1.5).")

    # -------------------------------------------------------------------------
    # 7. PENGUJIAN SCC PADA GRAF TIDAK STRONGLY CONNECTED DENGAN LARGEST SCC
    # Siklus (1 -> 2 -> 3 -> 1) ditambah daun (4) dan sumber (5):
    # 5 -> 1 -> 2 -> 3 -> 1
    # 2 -> 4
    # Komponen kuat:
    # SCC 1: {1, 2, 3} (ukuran 3) -> Largest SCC!
    # SCC 2: {4} (ukuran 1)
    # SCC 3: {5} (ukuran 1)
    # Total nodes = 5, Largest SCC = 3 (60.0%)
    # Rata-rata lintasan terpendek dihitung pada Largest SCC {1, 2, 3} -> 1.5
    # -------------------------------------------------------------------------
    print("\n[7] PENGUJIAN LARGEST SCC PADA GRAF CAMPURAN (KOMPONEN TERPISAH)")
    G_mixed = nx.DiGraph()
    G_mixed.add_nodes_from([1, 2, 3, 4, 5])
    G_mixed.add_edges_from([(1, 2), (2, 3), (3, 1), (5, 1), (2, 4)])
    analyzer_mixed = GraphAnalysis(G_mixed)
    scc_mixed = analyzer_mixed.get_scc_and_shortest_path()

    assert scc_mixed["is_strongly_connected"] is False, "Mixed graph is not strongly connected"
    assert scc_mixed["num_scc"] == 3, f"Expected 3 SCCs, got {scc_mixed['num_scc']}"
    assert scc_mixed["largest_scc_size"] == 3, f"Largest SCC size expected 3, got {scc_mixed['largest_scc_size']}"
    assert scc_mixed["largest_scc_pct"] == 60.0, f"Largest SCC pct expected 60.0%, got {scc_mixed['largest_scc_pct']}"
    assert scc_mixed["avg_shortest_path"] == 1.5, f"Avg shortest path on largest SCC expected 1.5, got {scc_mixed['avg_shortest_path']}"
    print("    [OK] Largest SCC pada graf web campuran teridentifikasi dan dihitung dengan benar (3 node, 60%, path=1.5).")

    # -------------------------------------------------------------------------
    # 8. PENGUJIAN NETWORK DENSITY & SELF-LOOPS
    # Graf sederhana 3 node: 1->2, 2->3. N=3, E=2. Max possible E = 3 * 2 = 6.
    # Density = 2 / 6 = 0.333333 (33.3333%)
    # Tambah self-loop 1->1:
    # NetworkX density memperhitungkan edges: E / (N*(N-1))
    # -------------------------------------------------------------------------
    print("\n[8] PENGUJIAN NETWORK DENSITY & SELF-LOOPS")
    G_dens = nx.DiGraph()
    G_dens.add_nodes_from([1, 2, 3])
    G_dens.add_edges_from([(1, 2), (2, 3)])
    analyzer_dens = GraphAnalysis(G_dens)
    val_d, pct_d, note_d = analyzer_dens.get_network_density()

    assert round(val_d, 4) == 0.3333, f"Expected density 0.3333, got {val_d}"
    assert round(pct_d, 2) == 33.33, f"Expected density % 33.33, got {pct_d}"
    assert "sederhana" in note_d.lower(), "Standard explanation note"

    # Tambah self loop
    G_dens.add_edge(1, 1)
    analyzer_loop = GraphAnalysis(G_dens)
    val_loop, pct_loop, note_loop = analyzer_loop.get_network_density()
    assert "self-loop" in note_loop.lower(), "Self-loop note must be present"
    print("    [OK] Network density dan deteksi self-loop terverifikasi.")

    # -------------------------------------------------------------------------
    # 9. PENGUJIAN TABEL METRIK PER-NODE (PER-NODE ANALYSIS TABLE)
    # Periksa kelengkapan seluruh kolom dan pengurutan default
    # -------------------------------------------------------------------------
    print("\n[9] PENGUJIAN TABEL METRIK PER-NODE")
    G_table = nx.DiGraph()
    G_table.add_node(1, url="https://trunojoyo.ac.id/", title="Beranda", domain="trunojoyo.ac.id", depth=0)
    G_table.add_node(2, url="https://trunojoyo.ac.id/profil", title="Profil", domain="trunojoyo.ac.id", depth=1)
    G_table.add_edge(1, 2)
    G_table.add_edge(2, 1)

    analyzer_table = GraphAnalysis(G_table)
    table_data = analyzer_table.get_per_node_analysis()

    assert len(table_data) == 2, "Table rows must match node count"
    required_cols = {"page_id", "url", "title", "domain", "depth", "in_degree", "out_degree", "total_degree", "clustering"}
    for row in table_data:
        assert required_cols.issubset(row.keys()), f"Row missing required columns: {required_cols - set(row.keys())}"
        assert row["in_degree"] == 1, "In-degree check"
        assert row["out_degree"] == 1, "Out-degree check"
        assert row["total_degree"] == 2, "Total degree check"
    print("    [OK] Struktur data tabel per-node lengkap dengan seluruh kolom yang disyaratkan.")

    # -------------------------------------------------------------------------
    # 10. PENGUJIAN INTEGRASI DATABASE & ISOLASI SESI
    # Menggunakan sesi riil dari crawling terdahulu (misal sesi terbaru di database)
    # -------------------------------------------------------------------------
    print("\n[10] PENGUJIAN INTEGRASI DATABASE & ISOLASI SESI AKTUAL")
    app = create_app()
    with app.app_context():
        latest_session = CrawlSession.query.order_by(CrawlSession.id.desc()).first()
        if latest_session:
            G_db, stats_db = build_graph_from_session(latest_session.id)
            analyzer_db = GraphAnalysis(G_db)
            analysis_db = analyzer_db.get_full_analysis()

            assert analysis_db["total_nodes"] == stats_db["total_nodes"], "Nodes count must match"
            assert analysis_db["total_edges"] == stats_db["total_edges"], "Edges count must match"
            print(f"    [OK] Analisis sesi database #{latest_session.id} berhasil:")
            print(f"         - Total Node   : {analysis_db['total_nodes']}")
            print(f"         - Total Edge   : {analysis_db['total_edges']}")
            print(f"         - Avg In/Out   : {analysis_db['avg_in_degree']} / {analysis_db['avg_out_degree']}")
            print(f"         - Avg Total Deg: {analysis_db['avg_total_degree']}")
            print(f"         - Density      : {analysis_db['density_percent']}%")
            print(f"         - Avg Cluster  : {analysis_db['avg_clustering']}")
            print(f"         - Num SCC      : {analysis_db['scc']['num_scc']}")
            print(f"         - Largest SCC  : {analysis_db['scc']['largest_scc_size']} ({analysis_db['scc']['largest_scc_pct']}%)")
            print(f"         - Shortest Path: {analysis_db['scc']['avg_shortest_path']}")
        else:
            print("    [SKIP] Tidak ada sesi di database untuk pengujian sesi langsung.")

    # -------------------------------------------------------------------------
    # 11. PENGUJIAN ROUTE HTTP (/analysis dan /analysis/graph)
    # -------------------------------------------------------------------------
    print("\n[11] PENGUJIAN ROUTE HTTP & RESPONSE FORMAT")
    client = app.test_client()

    # Route /analysis
    res1 = client.get("/analysis")
    assert res1.status_code == 200, f"GET /analysis status {res1.status_code}"
    assert "Graph Analysis" in res1.text, "Response must contain 'Graph Analysis'"
    assert "Distribusi Derajat" in res1.text, "Response must contain degree distribution"
    print("    [OK] GET /analysis -> 200 OK & Template rendered.")

    # Route /analysis/graph
    res2 = client.get("/analysis/graph")
    assert res2.status_code == 200, f"GET /analysis/graph status {res2.status_code}"
    assert "Graph Analysis" in res2.text, "Response must contain 'Graph Analysis'"
    print("    [OK] GET /analysis/graph -> 200 OK & Template rendered.")

    # Route /analysis with session_id parameter
    if latest_session:
        res3 = client.get(f"/analysis?session_id={latest_session.id}")
        assert res3.status_code == 200, f"GET with session_id status {res3.status_code}"
        assert f"Sesi #{latest_session.id}" in res3.text, "Selected session must appear in response"
        print(f"    [OK] GET /analysis?session_id={latest_session.id} -> 200 OK.")

        # JSON Format API
        res_json = client.get(f"/analysis?session_id={latest_session.id}&format=json")
        assert res_json.status_code == 200, "JSON API status 200"
        data_json = res_json.get_json()
        assert "analysis_data" in data_json, "JSON response contains analysis_data"
        assert data_json["session_id"] == latest_session.id, "JSON session_id match"
        assert "distributions" in data_json["analysis_data"], "JSON contains distributions"
        print("    [OK] GET /analysis?format=json -> 200 OK & JSON data verified.")

    # Invalid Session ID (Graceful fallback)
    res_invalid = client.get("/analysis?session_id=9999999", follow_redirects=True)
    assert res_invalid.status_code == 200, "Invalid session ID handled gracefully"
    print("    [OK] GET /analysis?session_id=9999999 -> Ditangani secara aman dengan fallback.")

    print("\n" + "=" * 70)
    print("       SEMUA PENGUJIAN TAHAP 5 BERHASIL (100% PASS)")
    print("=" * 70)
    return all_passed


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
