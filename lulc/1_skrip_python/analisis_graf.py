#!/usr/bin/env python3
"""
analisis_graf.py — Tahap 4: Bangun Tiga Graf Bibliometrik & Analisis NetworkX

Membaca referensi_long.csv (dari Tahap 3) dan hasil_gabungan.csv (opsional untuk
metadata jurnal pengutip), lalu membangun:
  1. Graf Sitasi Langsung (jurnal -> referensi)
  2. Graf Ko-sitasi (dua referensi dikutip bersama oleh jurnal yang sama)
  3. Graf Kopling Bibliografis (dua jurnal mengutip referensi yang sama)

Menghitung:
  - Klasterisasi Louvain & Modularity
  - Density graf
  - Degree, Weighted Degree, Betweenness Centrality per simpul
  - Peringkat referensi dengan ko-sitasi tertinggi
  - Uji ketahanan ambang (dikutip minimal k, bobot ko-sitasi minimal w)
"""

import argparse
import csv
import itertools
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

try:
    import networkx as nx
except ImportError:
    sys.exit("Modul 'networkx' belum terpasang. Jalankan: pip install networkx")


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")


def shorten_label(text: str, year: str = "", fallback: str = "", max_len: int = 42) -> str:
    base = (text or "").strip() or (fallback or "").strip()
    if len(base) > max_len:
        base = base[: max_len - 3].rstrip() + "..."
    return f"{base} ({year})" if year else base


def load_paper_metadata(gabungan_path: Path) -> dict[str, dict]:
    meta: dict[str, dict] = {}
    if not gabungan_path.exists():
        return meta
    with open(gabungan_path, "r", encoding="utf-8-sig", newline="") as f:
        for idx, row in enumerate(csv.DictReader(f), start=1):
            doi = (row.get("doi") or "").strip().lower()
            sid = (row.get("source_id") or "").strip()
            pid = doi or sid or f"paper_{idx}"
            meta[pid] = {
                "title": (row.get("title") or "").strip(),
                "year": (row.get("year") or "").strip(),
                "authors": (row.get("authors") or "").strip(),
                "journal": (row.get("journal") or "").strip(),
                "doi": doi,
            }
    return meta


def load_references_long(ref_csv: Path):
    """Baca referensi_long.csv dan kembalikan mapping paper->refs, ref_meta, paper_meta."""
    paper_refs: dict[str, set[str]] = defaultdict(set)
    paper_meta: dict[str, dict] = {}
    ref_meta: dict[str, dict] = {}
    ref_citers: dict[str, set[str]] = defaultdict(set)

    with open(ref_csv, "r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            pid = (row.get("paper_id") or "").strip()
            rid = (row.get("ref_id") or "").strip()
            if not pid or not rid:
                continue

            paper_refs[pid].add(rid)
            ref_citers[rid].add(pid)

            if pid not in paper_meta:
                paper_meta[pid] = {
                    "paper_id": pid,
                    "title": (row.get("paper_title") or "").strip(),
                    "year": (row.get("paper_year") or "").strip(),
                }
            if rid not in ref_meta:
                ref_meta[rid] = {
                    "ref_id": rid,
                    "doi": (row.get("ref_doi") or "").strip(),
                    "title": (row.get("ref_title") or "").strip(),
                    "year": (row.get("ref_year") or "").strip(),
                }
            else:
                if not ref_meta[rid]["title"] and row.get("ref_title"):
                    ref_meta[rid]["title"] = row["ref_title"].strip()
                if not ref_meta[rid]["year"] and row.get("ref_year"):
                    ref_meta[rid]["year"] = row["ref_year"].strip()
                if not ref_meta[rid]["doi"] and row.get("ref_doi"):
                    ref_meta[rid]["doi"] = row["ref_doi"].strip()

    return paper_refs, paper_meta, ref_meta, ref_citers


def compute_louvain_and_metrics(G: nx.Graph, seed: int = 42):
    """Hitung klaster Louvain, modularity, density, degree, weighted degree, betweenness."""
    n_nodes = G.number_of_nodes()
    n_edges = G.number_of_edges()
    density = round(float(nx.density(G)), 6) if n_nodes > 1 else 0.0

    # Untuk graf berarah, Louvain dijalankan pada proyeksi tak berarah
    G_undir = G.to_undirected() if G.is_directed() else G

    if n_nodes == 0:
        return {
            "nodes": 0,
            "edges": 0,
            "density": 0.0,
            "modularity": 0.0,
            "num_clusters": 0,
            "node_cluster": {},
            "degree": {},
            "weighted_degree": {},
            "betweenness": {},
        }

    if n_edges == 0:
        node_cluster = {n: i for i, n in enumerate(G.nodes())}
        modularity = 0.0
        num_clusters = n_nodes
    else:
        communities = nx.community.louvain_communities(G_undir, weight="weight", seed=seed)
        # Urutkan klaster dari anggota terbanyak agar nomor klaster stabil (0 = terbesar)
        communities = sorted(communities, key=len, reverse=True)
        modularity = round(float(nx.community.modularity(G_undir, communities, weight="weight")), 6)
        num_clusters = len(communities)
        node_cluster = {}
        for cid, comm in enumerate(communities):
            for n in comm:
                node_cluster[n] = cid

    degree = dict(G.degree())
    weighted_degree = {n: float(w) for n, w in G.degree(weight="weight")}
    betweenness = {
        n: round(float(v), 6)
        for n, v in nx.betweenness_centrality(G, normalized=True).items()
    }

    return {
        "nodes": n_nodes,
        "edges": n_edges,
        "density": density,
        "modularity": modularity,
        "num_clusters": num_clusters,
        "node_cluster": node_cluster,
        "degree": degree,
        "weighted_degree": weighted_degree,
        "betweenness": betweenness,
    }


def build_direct_citation_graph(paper_refs, paper_meta, ref_meta) -> nx.DiGraph:
    """Graf 1: Sitasi langsung (jurnal pengutip -> referensi)."""
    G = nx.DiGraph()
    for pid, refs in paper_refs.items():
        pm = paper_meta.get(pid, {})
        if pid not in G:
            G.add_node(
                pid,
                node_type="paper",
                title=pm.get("title", ""),
                year=pm.get("year", ""),
                label=shorten_label(pm.get("title", ""), pm.get("year", ""), pid),
            )
        else:
            # Jika jurnal juga pernah dikutip sebagai referensi oleh jurnal lain
            G.nodes[pid]["node_type"] = "paper_and_ref"

        for rid in refs:
            rm = ref_meta.get(rid, {})
            if rid not in G:
                G.add_node(
                    rid,
                    node_type="reference",
                    title=rm.get("title", ""),
                    year=rm.get("year", ""),
                    doi=rm.get("doi", ""),
                    label=shorten_label(rm.get("title", ""), rm.get("year", ""), rid),
                )
            elif G.nodes[rid].get("node_type") == "paper":
                G.nodes[rid]["node_type"] = "paper_and_ref"

            if pid != rid:
                G.add_edge(pid, rid, weight=1)
    return G


def compute_cocitation_pairs(paper_refs, ref_citers):
    """Hitung bobot pasangan ko-sitasi untuk semua referensi."""
    pair_counts: Counter[tuple[str, str]] = Counter()
    for _pid, refs in paper_refs.items():
        sorted_refs = sorted(refs)
        for r1, r2 in itertools.combinations(sorted_refs, 2):
            pair_counts[(r1, r2)] += 1
    cited_counts = {rid: len(citers) for rid, citers in ref_citers.items()}
    return pair_counts, cited_counts


def build_cocitation_graph(
    pair_counts: Counter,
    cited_counts: dict[str, int],
    ref_meta: dict[str, dict],
    min_cited: int = 2,
    min_cocite: int = 1,
) -> nx.Graph:
    """Graf 2: Ko-sitasi (dua referensi dikutip bersama oleh jurnal yang sama)."""
    eligible = {rid for rid, cnt in cited_counts.items() if cnt >= min_cited}
    G = nx.Graph()
    for rid in eligible:
        rm = ref_meta.get(rid, {})
        G.add_node(
            rid,
            node_type="reference",
            title=rm.get("title", ""),
            year=rm.get("year", ""),
            doi=rm.get("doi", ""),
            cited_count=cited_counts.get(rid, 0),
            label=shorten_label(rm.get("title", ""), rm.get("year", ""), rid),
        )

    for (r1, r2), w in pair_counts.items():
        if w >= min_cocite and r1 in eligible and r2 in eligible:
            G.add_edge(r1, r2, weight=w)

    # Hapus simpul terisolasi (tidak punya pasangan ko-sitasi setelah ambang w)
    isolated = [n for n, d in G.degree() if d == 0]
    G.remove_nodes_from(isolated)
    return G


def build_bibliographic_coupling_graph(
    paper_refs: dict[str, set[str]],
    paper_meta: dict[str, dict],
    extra_paper_meta: dict[str, dict],
    min_shared: int = 1,
) -> nx.Graph:
    """Graf 3: Kopling bibliografis (dua jurnal mengutip referensi yang sama)."""
    G = nx.Graph()
    pids = sorted(paper_refs.keys())
    for pid in pids:
        pm = paper_meta.get(pid, {})
        em = extra_paper_meta.get(pid, {})
        title = pm.get("title") or em.get("title", "")
        year = pm.get("year") or em.get("year", "")
        G.add_node(
            pid,
            node_type="paper",
            title=title,
            year=year,
            journal=em.get("journal", ""),
            authors=em.get("authors", ""),
            ref_count=len(paper_refs[pid]),
            label=shorten_label(title, year, pid),
        )

    for p1, p2 in itertools.combinations(pids, 2):
        shared = len(paper_refs[p1] & paper_refs[p2])
        if shared >= min_shared:
            G.add_edge(p1, p2, weight=shared)

    isolated = [n for n, d in G.degree() if d == 0]
    G.remove_nodes_from(isolated)
    return G


def export_graph_csvs(G: nx.Graph, metrics: dict, prefix: Path, directed: bool = False) -> list[dict]:
    """Simpan tabel nodes dan edges graf ke CSV."""
    node_rows = []
    for n, attrs in G.nodes(data=True):
        row = {
            "id": n,
            "label": attrs.get("label", n),
            "title": attrs.get("title", ""),
            "year": attrs.get("year", ""),
            "node_type": attrs.get("node_type", ""),
            "cluster": metrics["node_cluster"].get(n, -1),
            "degree": metrics["degree"].get(n, 0),
            "weighted_degree": metrics["weighted_degree"].get(n, 0.0),
            "betweenness": metrics["betweenness"].get(n, 0.0),
            "cited_count": attrs.get("cited_count", ""),
            "ref_count": attrs.get("ref_count", ""),
            "doi": attrs.get("doi", ""),
            "journal": attrs.get("journal", ""),
        }
        if directed:
            row["in_degree"] = G.in_degree(n)
            row["out_degree"] = G.out_degree(n)
        node_rows.append(row)

    node_rows.sort(key=lambda r: (r["weighted_degree"], r["degree"]), reverse=True)
    node_fields = list(node_rows[0].keys()) if node_rows else [
        "id", "label", "title", "year", "node_type", "cluster",
        "degree", "weighted_degree", "betweenness",
    ]
    with open(f"{prefix}_nodes.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=node_fields)
        w.writeheader()
        w.writerows(node_rows)

    edge_rows = [
        {"source": u, "target": v, "weight": d.get("weight", 1)}
        for u, v, d in G.edges(data=True)
    ]
    edge_rows.sort(key=lambda r: r["weight"], reverse=True)
    with open(f"{prefix}_edges.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["source", "target", "weight"])
        w.writeheader()
        w.writerows(edge_rows)

    return node_rows


def run_threshold_sensitivity(
    pair_counts: Counter,
    cited_counts: dict[str, int],
    ref_meta: dict[str, dict],
    k_values: list[int],
    w_values: list[int],
) -> list[dict]:
    """Uji ketahanan ambang graf ko-sitasi terhadap variasi (k, w)."""
    results = []
    for k in k_values:
        for w in w_values:
            G_test = build_cocitation_graph(
                pair_counts, cited_counts, ref_meta, min_cited=k, min_cocite=w
            )
            m = compute_louvain_and_metrics(G_test)
            top_node = ""
            if m["weighted_degree"]:
                best_id = max(m["weighted_degree"], key=lambda nid: m["weighted_degree"][nid])
                top_node = G_test.nodes[best_id].get("label", best_id)
            results.append({
                "min_cited_k": k,
                "min_cocite_w": w,
                "nodes": m["nodes"],
                "edges": m["edges"],
                "density": m["density"],
                "num_clusters": m["num_clusters"],
                "modularity": m["modularity"],
                "top_ref": top_node,
            })
    return results


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Bangun 3 graf bibliometrik (Sitasi Langsung, Ko-sitasi, Kopling Bibliografis)."
    )
    ap.add_argument("--ref-csv", default="hasil_slr/referensi_long.csv",
                    help="path ke referensi_long.csv")
    ap.add_argument("--gabungan-csv", default="hasil_slr/hasil_gabungan.csv",
                    help="path ke hasil_gabungan.csv (opsional)")
    ap.add_argument("--out-dir", default="hasil_slr/graf",
                    help="folder output analisis graf")
    ap.add_argument("--min-cited", type=int, default=2,
                    help="ambang minimal k: referensi dikutip minimal k jurnal (bawaan: 2)")
    ap.add_argument("--min-cocite", type=int, default=1,
                    help="ambang minimal w: bobot ko-sitasi minimal w (bawaan: 1)")
    ap.add_argument("--min-coupling", type=int, default=1,
                    help="ambang minimal referensi bersama untuk kopling bibliografis (bawaan: 1)")
    args = ap.parse_args()

    ref_csv = Path(args.ref_csv)
    if not ref_csv.exists():
        sys.exit(
            f"File tidak ditemukan: {ref_csv}\n"
            "Jalankan Tahap 3 terlebih dahulu:\n"
            "  python .\\1_skrip_python\\ekstrak_referensi.py"
        )

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    paper_refs, paper_meta, ref_meta, ref_citers = load_references_long(ref_csv)
    extra_meta = load_paper_metadata(Path(args.gabungan_csv))
    pair_counts, cited_counts = compute_cocitation_pairs(paper_refs, ref_citers)

    # 1. Graf Sitasi Langsung
    G_direct = build_direct_citation_graph(paper_refs, paper_meta, ref_meta)
    m_direct = compute_louvain_and_metrics(G_direct)
    export_graph_csvs(G_direct, m_direct, out_dir / "sitasi_langsung", directed=True)

    # 2. Graf Ko-sitasi (otomatis turunkan ke k=1 jika hasil kosong pada ambang default)
    used_k = args.min_cited
    G_cocite = build_cocitation_graph(
        pair_counts, cited_counts, ref_meta, min_cited=used_k, min_cocite=args.min_cocite
    )
    if G_cocite.number_of_nodes() == 0 and used_k > 1:
        used_k = 1
        G_cocite = build_cocitation_graph(
            pair_counts, cited_counts, ref_meta, min_cited=used_k, min_cocite=args.min_cocite
        )
    m_cocite = compute_louvain_and_metrics(G_cocite)
    cocite_nodes = export_graph_csvs(G_cocite, m_cocite, out_dir / "ko_sitasi", directed=False)

    # Peringkat referensi dengan ko-sitasi tertinggi
    rank_fields = [
        "rank", "id", "title", "year", "doi",
        "cited_count", "degree", "weighted_degree", "betweenness", "cluster",
    ]
    rank_rows = []
    for idx, row in enumerate(cocite_nodes, start=1):
        rank_rows.append({
            "rank": idx,
            "id": row["id"],
            "title": row["title"],
            "year": row["year"],
            "doi": row["doi"],
            "cited_count": row["cited_count"],
            "degree": row["degree"],
            "weighted_degree": row["weighted_degree"],
            "betweenness": row["betweenness"],
            "cluster": row["cluster"],
        })
    with open(out_dir / "peringkat_ko_sitasi.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rank_fields)
        w.writeheader()
        w.writerows(rank_rows)

    # 3. Graf Kopling Bibliografis
    G_coupling = build_bibliographic_coupling_graph(
        paper_refs, paper_meta, extra_meta, min_shared=args.min_coupling
    )
    m_coupling = compute_louvain_and_metrics(G_coupling)
    export_graph_csvs(G_coupling, m_coupling, out_dir / "kopling_bibliografis", directed=False)

    # 4. Uji Ketahanan Ambang (k dikutip minimal, w ko-sitasi minimal)
    sensitivity = run_threshold_sensitivity(
        pair_counts,
        cited_counts,
        ref_meta,
        k_values=[1, 2, 3, 4, 5],
        w_values=[1, 2, 3],
    )
    sens_fields = [
        "min_cited_k", "min_cocite_w", "nodes", "edges",
        "density", "num_clusters", "modularity", "top_ref",
    ]
    with open(out_dir / "uji_ketahanan_ambang.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=sens_fields)
        w.writeheader()
        w.writerows(sensitivity)

    summary = {
        "input_csv": str(ref_csv),
        "total_papers": len(paper_refs),
        "total_unique_refs": len(ref_meta),
        "sitasi_langsung": {
            "nodes": m_direct["nodes"],
            "edges": m_direct["edges"],
            "density": m_direct["density"],
            "modularity": m_direct["modularity"],
            "num_clusters": m_direct["num_clusters"],
        },
        "ko_sitasi": {
            "min_cited_k": used_k,
            "min_cocite_w": args.min_cocite,
            "nodes": m_cocite["nodes"],
            "edges": m_cocite["edges"],
            "density": m_cocite["density"],
            "modularity": m_cocite["modularity"],
            "num_clusters": m_cocite["num_clusters"],
        },
        "kopling_bibliografis": {
            "min_shared": args.min_coupling,
            "nodes": m_coupling["nodes"],
            "edges": m_coupling["edges"],
            "density": m_coupling["density"],
            "modularity": m_coupling["modularity"],
            "num_clusters": m_coupling["num_clusters"],
        },
    }
    (out_dir / "ringkasan_graf.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print("=" * 72)
    print("RINGKASAN ANALISIS TIGA GRAF BIBLIOMETRIK")
    print("=" * 72)
    for key, label in [
        ("sitasi_langsung", "1. Sitasi Langsung     "),
        ("ko_sitasi", f"2. Ko-sitasi (k>={used_k},w>={args.min_cocite})"),
        ("kopling_bibliografis", f"3. Kopling Bib. (s>={args.min_coupling}) "),
    ]:
        s = summary[key]
        print(
            f"{label} | Simpul: {s['nodes']:4d} | Sisi: {s['edges']:5d} | "
            f"Density: {s['density']:.4f} | Klaster: {s['num_clusters']:3d} | "
            f"Modularity: {s['modularity']:.4f}"
        )

    print("\nTOP 10 REFERENSI KO-SITASI TERTINGGI:")
    for r in rank_rows[:10]:
        judul = (r["title"] or r["id"])[:60]
        print(
            f"  #{r['rank']:2d} | w_deg={r['weighted_degree']:5.0f} | deg={r['degree']:3d} | "
            f"dikutip={r['cited_count']:2d} | betw={r['betweenness']:.4f} | "
            f"klaster={r['cluster']} | {judul} ({r['year']})"
        )

    print("\nUJI KETAHANAN AMBANG (k = min dikutip, w = min bobot ko-sitasi):")
    for row in sensitivity:
        if row["nodes"] == 0 and row["min_cited_k"] > 2:
            continue
        print(
            f"  k={row['min_cited_k']}, w={row['min_cocite_w']} -> "
            f"Simpul={row['nodes']:4d}, Sisi={row['edges']:5d}, "
            f"Density={row['density']:.4f}, Klaster={row['num_clusters']:2d}, "
            f"Modularity={row['modularity']:.4f}"
        )

    print(f"\nSemua hasil disimpan di folder: {out_dir}")


if __name__ == "__main__":
    main()
