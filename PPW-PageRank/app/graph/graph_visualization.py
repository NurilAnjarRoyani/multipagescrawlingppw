import html
import logging
import networkx as nx
from app.graph.pagerank import calculate_pagerank

logger = logging.getLogger(__name__)


def prepare_graph_visualization_data(G: nx.DiGraph, pagerank_data: dict = None) -> dict:
    """
    Format NetworkX directed graph into Vis.js network JSON structure,
    integrating PageRank metrics so that node visual sizes, rankings, colors,
    and tooltips are 100% synchronized with the PageRank algorithm results.

    :param G: NetworkX directed graph.
    :param pagerank_data: Optional dict mapping node_id -> {"score": float, "rank": int}
                          or node_id -> float. If None, PageRank is computed on the fly.
    :return: dict with nodes, edges, links_detail_map, and statistics.
    """
    num_nodes = G.number_of_nodes()
    if num_nodes == 0:
        return {
            "nodes": [],
            "edges": [],
            "links_detail_map": {},
            "total_nodes": 0,
            "total_edges": 0,
        }

    # 1. Ensure PageRank scores and rankings are available
    pr_map = {}
    if pagerank_data and isinstance(pagerank_data, dict) and len(pagerank_data) > 0:
        # Case A: If pagerank_data is the full dict returned by calculate_pagerank / PageRankCalculator
        if "ranked_list" in pagerank_data and isinstance(pagerank_data["ranked_list"], list):
            for item in pagerank_data["ranked_list"]:
                pr_map[item["page_id"]] = {
                    "score": float(item["pagerank_score"]),
                    "rank": int(item["ranking_position"]),
                }
        elif "scores" in pagerank_data and isinstance(pagerank_data["scores"], dict):
            sorted_items = sorted(pagerank_data["scores"].items(), key=lambda x: x[1], reverse=True)
            for rank, (nid, score) in enumerate(sorted_items, start=1):
                pr_map[nid] = {"score": float(score), "rank": rank}
        else:
            # Check if values are dicts with 'score' or raw numbers
            sample_val = next(iter(pagerank_data.values()))
            if isinstance(sample_val, dict) and ("score" in sample_val or "pagerank_score" in sample_val):
                for nid, val in pagerank_data.items():
                    sc = val.get("score", val.get("pagerank_score", 0.0))
                    rk = val.get("rank", val.get("ranking_position", 0))
                    pr_map[nid] = {"score": float(sc), "rank": int(rk)}
            elif isinstance(sample_val, (int, float)):
                sorted_items = sorted(pagerank_data.items(), key=lambda x: x[1], reverse=True)
                for rank, (nid, score) in enumerate(sorted_items, start=1):
                    pr_map[nid] = {"score": float(score), "rank": rank}

    # If pr_map is still empty (e.g. pagerank_data was None or couldn't be parsed)
    if not pr_map:
        # Compute PageRank automatically on G so visual is always consistent with PageRank!
        try:
            calc_res = calculate_pagerank(G)
            for item in calc_res.get("ranked_list", []):
                pr_map[item["page_id"]] = {
                    "score": float(item["pagerank_score"]),
                    "rank": int(item["ranking_position"]),
                }
        except Exception as e:
            logger.warning(f"Could not compute fallback PageRank for visualization: {e}")
            uniform = 1.0 / num_nodes if num_nodes > 0 else 0.0
            for idx, nid in enumerate(G.nodes(), start=1):
                pr_map[nid] = {"score": uniform, "rank": idx}

    # Fill any missing nodes in pr_map
    scores_list = [pr_map[nid]["score"] for nid in G.nodes() if nid in pr_map]
    min_score = min(scores_list) if scores_list else 0.0
    max_score = max(scores_list) if scores_list else 1.0
    score_range = max_score - min_score

    in_degrees = dict(G.in_degree())
    out_degrees = dict(G.out_degree())

    nodes_data = []
    links_detail_map = {}

    for nid in G.nodes():
        data = G.nodes[nid]
        raw_url = data.get("url", f"page_{nid}")
        raw_title = data.get("title", "(Tanpa Judul)")
        raw_domain = data.get("domain", "")
        depth = data.get("depth", 0)
        status_code = data.get("status_code", 200)

        in_deg = in_degrees.get(nid, 0)
        out_deg = out_degrees.get(nid, 0)

        pr_info = pr_map.get(nid, {"score": 1.0 / num_nodes, "rank": num_nodes})
        pr_score = pr_info["score"]
        pr_rank = pr_info["rank"]

        # XSS sanitization
        safe_url = html.escape(raw_url)
        safe_title = html.escape(raw_title)
        safe_domain = html.escape(raw_domain)

        # Truncate label for display in node circle
        display_label = raw_title if len(raw_title) <= 22 else raw_title[:19] + "..."
        if not display_label or display_label == "(Tanpa Judul)":
            display_label = raw_domain or f"ID:{nid}"
        safe_label = html.escape(display_label)

        # Visual node size based directly on PageRank score!
        # Scaled between size 12 (lowest PageRank) and 42 (highest PageRank)
        if score_range > 1e-9:
            normalized_ratio = (pr_score - min_score) / score_range
            node_size = int(12 + normalized_ratio * 30)
        else:
            node_size = 18

        # Visual styling based on actual PageRank Rank & Characteristics
        if in_deg == 0 and out_deg == 0:
            # Isolated node
            bg_color = "#94a3b8"
            border_color = "#64748b"
            rank_label = f"#{pr_rank}"
        elif pr_rank == 1:
            # Rank 1: Gold Champion (Highest PageRank Authority)
            bg_color = "#f59e0b"
            border_color = "#b45309"
            rank_label = "#1 (Top)"
        elif pr_rank == 2:
            # Rank 2: Silver
            bg_color = "#64748b"
            border_color = "#334155"
            rank_label = "#2"
        elif pr_rank == 3:
            # Rank 3: Bronze
            bg_color = "#d97706"
            border_color = "#78350f"
            rank_label = "#3"
        elif pr_rank <= 10 or (num_nodes > 10 and pr_rank <= max(3, int(num_nodes * 0.15))):
            # Top 10 / High PageRank Authority
            bg_color = "#2563eb"
            border_color = "#1d4ed8"
            rank_label = f"#{pr_rank}"
        elif out_deg == 0:
            # Dangling node with standard rank
            bg_color = "#38bdf8"
            border_color = "#0284c7"
            rank_label = f"#{pr_rank}"
        else:
            # Standard connected node
            bg_color = "#60a5fa"
            border_color = "#2563eb"
            rank_label = f"#{pr_rank}"

        # Comprehensive Tooltip showing PageRank rank and score alongside connectivity
        tooltip = (
            f"<div style='font-family: sans-serif; line-height: 1.4; padding: 4px;'>"
            f"<strong style='color: #2563eb;'>Peringkat PageRank: #{pr_rank}</strong><br>"
            f"<b>Skor PageRank:</b> {pr_score:.8f}<br>"
            f"<b>Page ID:</b> #{nid}<br>"
            f"<b>Judul:</b> {safe_title}<br>"
            f"<b>URL:</b> {safe_url}<br>"
            f"<b>Domain:</b> {safe_domain}<br>"
            f"<b>In-Degree:</b> {in_deg} | <b>Out-Degree:</b> {out_deg}<br>"
            f"<b>Kedalaman:</b> {depth}"
            f"</div>"
        )

        nodes_data.append({
            "id": nid,
            "label": f"#{pr_rank} {safe_label}",
            "title": tooltip,
            "full_url": raw_url,
            "full_title": raw_title,
            "domain": raw_domain,
            "depth": depth,
            "status_code": status_code,
            "in_degree": in_deg,
            "out_degree": out_deg,
            "pagerank_score": pr_score,
            "ranking_position": pr_rank,
            "value": node_size,  # Size matches PageRank!
            "color": {
                "background": bg_color,
                "border": border_color,
                "highlight": {"background": "#10b981", "border": "#059669"},
            },
            "font": {"color": "#ffffff", "size": 11, "face": "Plus Jakarta Sans"},
            "shape": "dot",
        })

        # Initialize inspector map for this node
        links_detail_map[nid] = {
            "page_id": nid,
            "url": raw_url,
            "title": raw_title,
            "domain": raw_domain,
            "depth": depth,
            "status_code": status_code,
            "in_degree": in_deg,
            "out_degree": out_deg,
            "pagerank_score": pr_score,
            "ranking_position": pr_rank,
            "incoming": [],
            "outgoing": [],
        }

    # Build directed edges
    edges_data = []
    for u, v, edata in G.edges(data=True):
        anchor_text = edata.get("anchor_text", "")
        safe_anchor = html.escape(anchor_text[:100]) if anchor_text else ""

        edges_data.append({
            "from": u,
            "to": v,
            "arrows": "to",
            "title": f"Tautan: '{safe_anchor}'" if safe_anchor else "Hyperlink",
            "color": {"color": "#cbd5e1", "highlight": "#2563eb"},
            "width": 1.2,
        })

        # Populate incoming and outgoing relationships
        if u in links_detail_map and v in links_detail_map:
            links_detail_map[u]["outgoing"].append({
                "source_id": u,
                "target_id": v,
                "source_url": G.nodes[u].get("url", ""),
                "target_url": G.nodes[v].get("url", ""),
                "title": G.nodes[v].get("title", "(Tanpa Judul)"),
                "anchor": anchor_text,
            })
            links_detail_map[v]["incoming"].append({
                "source_id": u,
                "target_id": v,
                "source_url": G.nodes[u].get("url", ""),
                "target_url": G.nodes[v].get("url", ""),
                "title": G.nodes[u].get("title", "(Tanpa Judul)"),
                "anchor": anchor_text,
            })

    return {
        "nodes": nodes_data,
        "edges": edges_data,
        "links_detail_map": links_detail_map,
        "total_nodes": num_nodes,
        "total_edges": len(edges_data),
    }
