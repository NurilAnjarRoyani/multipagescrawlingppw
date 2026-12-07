#!/usr/bin/env python3
"""
app.py — Tahap 5: Dashboard Web Akademik Analisis Bibliometrik (Flask + Plotly)

Menyajikan 5 tab interaktif tanpa emoji:
  1. Ringkasan
  2. Peta Ko-sitasi
  3. Jaringan Sitasi
  4. Kopling Bibliografis
  5. Tabel

Klaster Louvain pada setiap graf dapat diberi nama kustom dan disimpan permanen
ke hasil_slr/graf/nama_klaster.json.
"""

import csv
import json
import math
import os
from collections import Counter, defaultdict
from pathlib import Path

import networkx as nx
import plotly.graph_objects as go
import plotly.offline as plotly_offline
from flask import Flask, Response, jsonify, render_template, request
from werkzeug.middleware.proxy_fix import ProxyFix


BASE_DIR = Path(__file__).resolve().parent
HASIL_DIR = Path(os.environ.get("SLR_HASIL_DIR", str(BASE_DIR / "hasil_slr")))
GRAF_DIR = Path(os.environ.get("SLR_GRAF_DIR", str(HASIL_DIR / "graf")))
CLUSTER_NAMES_PATH = GRAF_DIR / "nama_klaster.json"

# Palet warna akademik yang kontras dan mudah dibedakan
ACADEMIC_PALETTE = [
    "#1b365d",  # navy
    "#8c2d19",  # terracotta
    "#2e6f40",  # forest green
    "#6b4c9a",  # muted violet
    "#b45309",  # amber brown
    "#0f766e",  # deep teal
    "#9d174d",  # burgundy
    "#374151",  # slate
    "#2563eb",  # cobalt
    "#65a30d",  # olive
    "#be123c",  # crimson
    "#4f46e5",  # indigo
]

GRAPH_FILES = {
    "ko_sitasi": {
        "title": "Peta Ko-sitasi Referensi",
        "nodes": "ko_sitasi_nodes.csv",
        "edges": "ko_sitasi_edges.csv",
        "directed": False,
    },
    "sitasi_langsung": {
        "title": "Jaringan Sitasi Langsung",
        "nodes": "sitasi_langsung_nodes.csv",
        "edges": "sitasi_langsung_edges.csv",
        "directed": True,
    },
    "kopling_bibliografis": {
        "title": "Jaringan Kopling Bibliografis",
        "nodes": "kopling_bibliografis_nodes.csv",
        "edges": "kopling_bibliografis_edges.csv",
        "directed": False,
    },
}

app = Flask(__name__, template_folder=str(BASE_DIR / "templates"))
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

_PLOTLY_JS_CACHE: str | None = None
_LAYOUT_CACHE: dict[tuple, dict[str, tuple[float, float]]] = {}


def read_csv_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def read_json_file(path: Path, default=None):
    if not path.exists():
        return {} if default is None else default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {} if default is None else default


def to_int(val, default: int = 0) -> int:
    try:
        return int(float(val))
    except (TypeError, ValueError):
        return default


def to_float(val, default: float = 0.0) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


DEFAULT_CLUSTER_NAMES: dict[str, dict[str, str]] = {
    "ko_sitasi": {
        "0": "Fondasi Deep Learning & Morfometri Daun (ResNet, ViT)",
        "1": "SLR & Model Hybrid/Multispektral Tanaman Obat",
        "2": "CNN Klasifikasi Tanaman Obat di Alam (AyurLeaf)",
        "3": "Transfer Learning, Ensemble & Attention Tanaman Obat",
        "4": "Pengenalan Daun Obat Multi-Class Berbasis CNN",
        "5": "Profil Kimia & Kromatografi Herbal",
        "6": "NLP, RNN/GRU & Teks Pengobatan Tradisional",
    },
    "kopling_bibliografis": {
        "0": "CNN Ringan & Bagian Tanaman Obat",
        "1": "Komparasi CNN & Dataset Herbal Asia",
        "2": "Model Hybrid, Dual-Backbone & Multimodal Herbal",
        "3": "Ensemble, Explainable AI & Transformer Herbal",
        "4": "Profil Kimia Multi-Komponen Herbal",
        "5": "Diagnosis Citra Pengobatan Tradisional",
    },
    "sitasi_langsung": {
        "0": "Komparasi CNN Ringan & Dataset Tanaman Obat",
        "1": "Dual-Backbone Feature Fusion & Transfer Learning",
        "2": "Multi-Task Learning & Pengenalan Herbal Tiongkok",
        "3": "Profil Kimia & Kuantifikasi Senyawa Herbal",
        "4": "Model Hybrid Aromatik & Klasifikasi Multi-Label",
        "5": "Fine-Grained Identification & Dataset Herbal Lokal",
        "6": "Fingerprinting Kimia, Sensor & Attention CNN",
        "7": "Ensemble Tree/Neural & Explainable AI Tanaman Obat",
        "8": "Optimasi Transfer Learning & MobileNet Daun Obat",
        "9": "NLP Multi-Task, RoBERTa & Diferensiasi Sindrom TCM",
        "10": "Klasifikasi Formula TCM Berbasis BiLSTM-CNN & Teks",
        "11": "Karakterisasi Metabolik Herbal (FT-NIR, GC-MS & ResNet)",
        "12": "Klasifikasi Penyakit Daun Tanaman Obat (ConvLSTM U-Net)",
        "13": "Spektroskopi Terahertz & 2D-COS Asal Herbal",
        "14": "Rekomendasi Obat Herbal Berbasis Multi-Task & GNN",
        "15": "Deteksi Kanker Mulut & Citra Medis Lidah-Bibir",
        "16": "Diagnosis Citra Lidah & Wajah Berbasis Deep Learning",
        "17": "Klasifikasi Tanaman Herbal Indonesia & Multi-Paradigm AI",
        "18": "Farmakologi Jaringan & Klasifikasi Meridian Fitokimia",
        "19": "Segmentasi & Analisis Warna Diagnosis Lidah Otomatis",
        "20": "Arsitektur Capsule-Hybrid & Panduan Tanaman Obat",
        "21": "Multimodal Visual-Teks & Transformer Tanaman Obat",
        "22": "Penalaran Spektroskopi Inframerah Berbasis LLM",
        "23": "Komparasi Model Deep Learning Klasifikasi Daun Herbal",
        "24": "Evaluasi Mutu Pengolahan Korteks Herbal Berbasis AI",
        "25": "Klasifikasi Spektra Inframerah Herbal Berbasis TabNet",
        "26": "Klasifikasi Bunga Herbal & Attention Spektral",
        "27": "Deteksi Penyakit Daun Tulsi & Tanaman Obat",
        "28": "Pencitraan Hiperspektral & Asal Geografis Herbal",
        "29": "Identifikasi Citra Herbal Tiongkok & Fusi Multi-Skala",
    },
}


def load_cluster_names() -> dict[str, dict[str, str]]:
    merged = {g: dict(m) for g, m in DEFAULT_CLUSTER_NAMES.items()}
    data = read_json_file(CLUSTER_NAMES_PATH, default={})
    if isinstance(data, dict):
        for g, mapping in data.items():
            if isinstance(mapping, dict):
                merged.setdefault(g, {})
                for k, v in mapping.items():
                    val = str(v).strip()
                    if val:
                        merged[g][str(k)] = val
    return merged


def save_cluster_names(all_names: dict[str, dict[str, str]]) -> None:
    GRAF_DIR.mkdir(parents=True, exist_ok=True)
    CLUSTER_NAMES_PATH.write_text(
        json.dumps(all_names, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def get_cluster_label(graph_key: str, cluster_id: int, custom_names: dict) -> str:
    g_map = custom_names.get(graph_key, {})
    name = (g_map.get(str(cluster_id)) or "").strip()
    if name:
        return f"Klaster {cluster_id}: {name}"
    return f"Klaster {cluster_id}"


def build_year_distribution_figure(papers: list[dict]) -> dict:
    counts = Counter()
    for p in papers:
        y = (p.get("year") or "").strip()
        if y.isdigit():
            counts[y] += 1
    years = sorted(counts.keys())
    values = [counts[y] for y in years]

    fig = go.Figure(
        data=[
            go.Bar(
                x=years,
                y=values,
                marker_color="#1b365d",
                text=values,
                textposition="outside",
                hovertemplate="Tahun %{x}<br>Jumlah Artikel: %{y}<extra></extra>",
            )
        ]
    )
    fig.update_layout(
        title=dict(text="Distribusi Publikasi per Tahun", font=dict(size=15, color="#1b365d")),
        xaxis=dict(title="Tahun Publikasi", type="category", gridcolor="#edf2f7"),
        yaxis=dict(title="Jumlah Artikel", gridcolor="#edf2f7", rangemode="tozero"),
        plot_bgcolor="#ffffff",
        paper_bgcolor="#ffffff",
        margin=dict(l=50, r=20, t=50, b=45),
        height=320,
    )
    return json.loads(fig.to_json())


def build_sensitivity_figure(sens_rows: list[dict]) -> dict:
    filtered = [r for r in sens_rows if to_int(r.get("nodes")) > 0]
    labels = [f"k={r['min_cited_k']}, w={r['min_cocite_w']}" for r in filtered]
    nodes_vals = [to_int(r.get("nodes")) for r in filtered]
    mod_vals = [to_float(r.get("modularity")) for r in filtered]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=labels,
            y=nodes_vals,
            name="Jumlah Simpul",
            marker_color="#94a3b8",
            yaxis="y1",
            hovertemplate="Ambang %{x}<br>Simpul: %{y}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=labels,
            y=mod_vals,
            name="Modularity",
            mode="lines+markers",
            line=dict(color="#8c2d19", width=2.5),
            marker=dict(size=7),
            yaxis="y2",
            hovertemplate="Ambang %{x}<br>Modularity: %{y:.4f}<extra></extra>",
        )
    )
    fig.update_layout(
        title=dict(
            text="Uji Ketahanan Ambang Ko-sitasi (Simpul vs Modularity)",
            font=dict(size=15, color="#1b365d"),
        ),
        xaxis=dict(title="Kombinasi Ambang (k, w)", tickangle=-25),
        yaxis=dict(title="Jumlah Simpul", gridcolor="#edf2f7"),
        yaxis2=dict(
            title="Modularity",
            overlaying="y",
            side="right",
            rangemode="tozero",
        ),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        plot_bgcolor="#ffffff",
        paper_bgcolor="#ffffff",
        margin=dict(l=50, r=55, t=65, b=65),
        height=320,
    )
    return json.loads(fig.to_json())


def compute_graph_payload(
    graph_key: str,
    *,
    max_nodes: int = 120,
    min_weight: int = 1,
    cluster_filter: str = "all",
    show_labels: bool = False,
):
    cfg = GRAPH_FILES[graph_key]
    raw_nodes = read_csv_rows(GRAF_DIR / cfg["nodes"])
    raw_edges = read_csv_rows(GRAF_DIR / cfg["edges"])
    custom_names = load_cluster_names()

    if not raw_nodes:
        return {
            "figure": None,
            "clusters": [],
            "stats": {"shown_nodes": 0, "shown_edges": 0, "total_nodes": 0, "total_edges": 0},
        }

    # Urutkan simpul berdasarkan weighted_degree lalu degree
    raw_nodes.sort(
        key=lambda r: (to_float(r.get("weighted_degree")), to_int(r.get("degree"))),
        reverse=True,
    )

    # Kumpulkan ringkasan seluruh klaster dari data lengkap untuk panel penamaan
    cluster_members: dict[int, list[dict]] = defaultdict(list)
    for r in raw_nodes:
        cid = to_int(r.get("cluster"), -1)
        cluster_members[cid].append(r)

    cluster_info = []
    for cid in sorted(cluster_members.keys(), key=lambda c: len(cluster_members[c]), reverse=True):
        members = cluster_members[cid]
        samples = [
            (m.get("label") or m.get("title") or m.get("id"))
            for m in members[:3]
        ]
        saved_name = (custom_names.get(graph_key, {}).get(str(cid)) or "").strip()
        cluster_info.append({
            "cluster_id": cid,
            "count": len(members),
            "custom_name": saved_name,
            "display_name": get_cluster_label(graph_key, cid, custom_names),
            "samples": samples,
        })

    # Filter klaster bila dipilih
    if cluster_filter != "all":
        target_cid = to_int(cluster_filter, -999)
        filtered_nodes = [r for r in raw_nodes if to_int(r.get("cluster"), -1) == target_cid]
    else:
        filtered_nodes = raw_nodes

    if max_nodes > 0:
        selected_nodes = filtered_nodes[:max_nodes]
    else:
        selected_nodes = filtered_nodes

    selected_ids = {r["id"] for r in selected_nodes}
    selected_edges = [
        e for e in raw_edges
        if e["source"] in selected_ids
        and e["target"] in selected_ids
        and to_float(e.get("weight"), 1.0) >= min_weight
    ]

    # Untuk graf besar, batasi edge yang digambar agar browser tetap responsif (urut bobot tertinggi)
    max_draw_edges = 1200
    if len(selected_edges) > max_draw_edges:
        selected_edges = sorted(
            selected_edges,
            key=lambda e: to_float(e.get("weight"), 1.0),
            reverse=True,
        )[:max_draw_edges]

    # Bangun graf NetworkX untuk layout posisi
    G = nx.DiGraph() if cfg["directed"] else nx.Graph()
    node_map = {r["id"]: r for r in selected_nodes}
    for r in selected_nodes:
        G.add_node(r["id"])
    for e in selected_edges:
        G.add_edge(e["source"], e["target"], weight=to_float(e.get("weight"), 1.0))

    cache_key = (graph_key, len(selected_nodes), len(selected_edges), cluster_filter, min_weight)
    pos = _LAYOUT_CACHE.get(cache_key)
    if pos is None:
        G_layout = G.to_undirected() if G.is_directed() else G
        k_param = 1.35 / math.sqrt(max(G_layout.number_of_nodes(), 1))
        pos = nx.spring_layout(G_layout, k=k_param, weight="weight", iterations=60, seed=42)
        _LAYOUT_CACHE[cache_key] = pos

    # Trace sisi (edges)
    edge_x, edge_y = [], []
    for e in selected_edges:
        u, v = e["source"], e["target"]
        if u in pos and v in pos:
            x0, y0 = pos[u]
            x1, y1 = pos[v]
            edge_x.extend([x0, x1, None])
            edge_y.extend([y0, y1, None])

    traces = [
        go.Scatter(
            x=edge_x,
            y=edge_y,
            mode="lines",
            line=dict(width=0.7, color="rgba(148, 163, 184, 0.45)"),
            hoverinfo="none",
            showlegend=False,
        )
    ]

    # Kelompokkan simpul per klaster agar legenda interaktif per klaster rapi
    by_cluster: dict[int, list[dict]] = defaultdict(list)
    for r in selected_nodes:
        by_cluster[to_int(r.get("cluster"), -1)].append(r)

    ordered_cids = sorted(by_cluster.keys(), key=lambda c: len(by_cluster[c]), reverse=True)
    max_wdeg = max((to_float(r.get("weighted_degree"), 1.0) for r in selected_nodes), default=1.0)
    if max_wdeg <= 0:
        max_wdeg = 1.0

    for idx, cid in enumerate(ordered_cids):
        members = by_cluster[cid]
        color = ACADEMIC_PALETTE[cid % len(ACADEMIC_PALETTE)] if cid >= 0 else "#64748b"
        nx_vals, ny_vals, sizes, texts, hovers, symbols = [], [], [], [], [], []

        for m in members:
            nid = m["id"]
            if nid not in pos:
                continue
            x, y = pos[nid]
            wdeg = to_float(m.get("weighted_degree"), 1.0)
            deg = to_int(m.get("degree"), 0)
            betw = to_float(m.get("betweenness"), 0.0)
            size = 9.0 + 24.0 * math.sqrt(max(wdeg, 0.0) / max_wdeg)

            ntype = (m.get("node_type") or "").strip()
            if cfg["directed"]:
                sym = "diamond" if ntype == "paper" else ("star" if ntype == "paper_and_ref" else "circle")
            else:
                sym = "circle"

            title = (m.get("title") or nid).strip()
            year = (m.get("year") or "-").strip()
            doi = (m.get("doi") or "-").strip()
            cited_cnt = m.get("cited_count", "")
            ref_cnt = m.get("ref_count", "")
            cluster_lbl = get_cluster_label(graph_key, cid, custom_names)

            extra_line = ""
            if cited_cnt != "":
                extra_line = f"<br>Dikutip dalam korpus: {cited_cnt}"
            elif ref_cnt != "":
                extra_line = f"<br>Jumlah referensi: {ref_cnt}"

            hover = (
                f"<b>{title}</b><br>"
                f"Tahun: {year} | Klaster: {cluster_lbl}<br>"
                f"Degree: {deg} | Weighted Degree: {wdeg:.1f} | Betweenness: {betw:.4f}"
                f"{extra_line}<br>"
                f"ID/DOI: {doi if doi != '-' else nid}"
            )

            nx_vals.append(x)
            ny_vals.append(y)
            sizes.append(size)
            symbols.append(sym)
            texts.append((m.get("label") or nid)[:30] if show_labels else "")
            hovers.append(hover)

        traces.append(
            go.Scatter(
                x=nx_vals,
                y=ny_vals,
                mode="markers+text" if show_labels else "markers",
                name=get_cluster_label(graph_key, cid, custom_names),
                text=texts,
                textposition="top center",
                textfont=dict(size=9, color="#1e293b"),
                hovertext=hovers,
                hoverinfo="text",
                marker=dict(
                    size=sizes,
                    color=color,
                    symbol=symbols,
                    opacity=0.88,
                    line=dict(width=1, color="#ffffff"),
                ),
            )
        )

    fig = go.Figure(data=traces)
    fig.update_layout(
        title=dict(text=cfg["title"], font=dict(size=16, color="#1b365d")),
        showlegend=True,
        legend=dict(
            title=dict(text="Klaster Louvain"),
            bgcolor="rgba(255,255,255,0.92)",
            bordercolor="#dce2ea",
            borderwidth=1,
            font=dict(size=11),
        ),
        hovermode="closest",
        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        plot_bgcolor="#fcfdfe",
        paper_bgcolor="#ffffff",
        margin=dict(l=15, r=15, t=48, b=15),
        height=620,
    )

    return {
        "figure": json.loads(fig.to_json()),
        "clusters": cluster_info,
        "stats": {
            "shown_nodes": len(selected_nodes),
            "shown_edges": len(selected_edges),
            "total_nodes": len(raw_nodes),
            "total_edges": len(raw_edges),
        },
    }


@app.route("/assets/plotly.min.js")
def serve_plotly_js():
    global _PLOTLY_JS_CACHE
    if _PLOTLY_JS_CACHE is None:
        _PLOTLY_JS_CACHE = plotly_offline.get_plotlyjs()
    return Response(
        _PLOTLY_JS_CACHE,
        mimetype="application/javascript",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@app.route("/")
def index():
    summary = read_json_file(GRAF_DIR / "ringkasan_graf.json", default={})
    papers = read_csv_rows(HASIL_DIR / "hasil_gabungan.csv")
    sens_rows = read_csv_rows(GRAF_DIR / "uji_ketahanan_ambang.csv")
    top_refs = read_csv_rows(GRAF_DIR / "peringkat_ko_sitasi.csv")[:10]

    data_ready = bool(summary)
    year_fig = build_year_distribution_figure(papers) if papers else None
    sens_fig = build_sensitivity_figure(sens_rows) if sens_rows else None

    return render_template(
        "index.html",
        data_ready=data_ready,
        summary=summary,
        total_corpus=len(papers),
        sens_rows=sens_rows,
        top_refs=top_refs,
        year_fig_json=json.dumps(year_fig),
        sens_fig_json=json.dumps(sens_fig),
    )


@app.route("/api/graph/<graph_key>")
def api_graph(graph_key: str):
    if graph_key not in GRAPH_FILES:
        return jsonify({"error": "Graf tidak ditemukan"}), 404

    default_max = 150 if graph_key == "sitasi_langsung" else 250
    max_nodes = request.args.get("max_nodes", default=default_max, type=int)
    min_weight = request.args.get("min_weight", default=1, type=int)
    cluster_filter = request.args.get("cluster", default="all", type=str)
    show_labels = request.args.get("labels", default="0", type=str) == "1"

    payload = compute_graph_payload(
        graph_key,
        max_nodes=max_nodes,
        min_weight=min_weight,
        cluster_filter=cluster_filter,
        show_labels=show_labels,
    )
    return jsonify(payload)


@app.route("/api/cluster-names", methods=["GET", "POST"])
def api_cluster_names():
    if request.method == "GET":
        return jsonify(load_cluster_names())

    body = request.get_json(silent=True) or {}
    graph_key = body.get("graph_key", "")
    names = body.get("names", {})
    if graph_key not in GRAPH_FILES or not isinstance(names, dict):
        return jsonify({"error": "Payload tidak valid"}), 400

    all_names = load_cluster_names()
    cleaned = {
        str(k): str(v).strip()
        for k, v in names.items()
        if str(v).strip()
    }
    all_names[graph_key] = cleaned
    save_cluster_names(all_names)
    return jsonify({"status": "ok", "names": cleaned})


@app.route("/api/table/<table_key>")
def api_table(table_key: str):
    custom_names = load_cluster_names()
    mapping = {
        "peringkat_ko_sitasi": (GRAF_DIR / "peringkat_ko_sitasi.csv", "ko_sitasi"),
        "ko_sitasi": (GRAF_DIR / "ko_sitasi_nodes.csv", "ko_sitasi"),
        "sitasi_langsung": (GRAF_DIR / "sitasi_langsung_nodes.csv", "sitasi_langsung"),
        "kopling_bibliografis": (GRAF_DIR / "kopling_bibliografis_nodes.csv", "kopling_bibliografis"),
        "uji_ambang": (GRAF_DIR / "uji_ketahanan_ambang.csv", None),
        "korpus": (HASIL_DIR / "hasil_gabungan.csv", None),
    }
    if table_key not in mapping:
        return jsonify({"error": "Tabel tidak dikenal"}), 404

    csv_path, graph_key = mapping[table_key]
    rows = read_csv_rows(csv_path)
    if graph_key:
        g_map = custom_names.get(graph_key, {})
        for r in rows:
            cid = str(r.get("cluster", ""))
            cname = g_map.get(cid, "")
            r["cluster_name"] = f"Klaster {cid}: {cname}" if cname else f"Klaster {cid}"

    return jsonify({"rows": rows, "total": len(rows)})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    host = os.environ.get("HOST", "0.0.0.0")
    print(f"Dashboard Bibliometrik berjalan di http://127.0.0.1:{port}")
    app.run(host=host, port=port, debug=False)
