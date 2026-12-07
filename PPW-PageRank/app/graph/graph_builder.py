import logging
import networkx as nx
from app.models import Link, Page

logger = logging.getLogger(__name__)


def calculate_graph_stats(G: nx.DiGraph) -> dict:
    """
    Calculate comprehensive topology statistics for a directed graph.
    Total degree of node v in directed graph is: degree(v) = in_degree(v) + out_degree(v).
    Average degree is sum(degree(v)) / N = (2 * E) / N.
    """
    num_nodes = G.number_of_nodes()
    num_edges = G.number_of_edges()

    if num_nodes == 0:
        return {
            "total_nodes": 0,
            "total_edges": 0,
            "nodes_with_incoming": 0,
            "nodes_with_outgoing": 0,
            "isolated_nodes": 0,
            "nodes_in_degree_zero": 0,
            "nodes_out_degree_zero": 0,
            "avg_in_degree": 0.0,
            "avg_out_degree": 0.0,
            "avg_degree": 0.0,
            "density": 0.0,
        }

    in_degrees = dict(G.in_degree())
    out_degrees = dict(G.out_degree())

    nodes_with_incoming = sum(1 for deg in in_degrees.values() if deg > 0)
    nodes_with_outgoing = sum(1 for deg in out_degrees.values() if deg > 0)
    isolated_nodes = sum(
        1 for n in G.nodes() if in_degrees.get(n, 0) == 0 and out_degrees.get(n, 0) == 0
    )
    nodes_in_degree_zero = sum(1 for deg in in_degrees.values() if deg == 0)
    nodes_out_degree_zero = sum(1 for deg in out_degrees.values() if deg == 0)

    avg_in_degree = num_edges / num_nodes
    avg_out_degree = num_edges / num_nodes
    # Total degree = in_degree + out_degree; sum over all nodes = 2 * num_edges
    avg_degree = (2.0 * num_edges) / num_nodes

    density = nx.density(G)

    return {
        "total_nodes": num_nodes,
        "total_edges": num_edges,
        "nodes_with_incoming": nodes_with_incoming,
        "nodes_with_outgoing": nodes_with_outgoing,
        "isolated_nodes": isolated_nodes,
        "nodes_in_degree_zero": nodes_in_degree_zero,
        "nodes_out_degree_zero": nodes_out_degree_zero,
        "avg_in_degree": avg_in_degree,
        "avg_out_degree": avg_out_degree,
        "avg_degree": avg_degree,
        "density": density,
    }


def build_graph_from_session(session_id: int) -> tuple[nx.DiGraph, dict]:
    """
    Construct a NetworkX Directed Graph (DiGraph) from MySQL data for a specific crawl session.
    - Only successful HTML pages are added as nodes.
    - Node ID is integer page.id to prevent collision and escaping issues.
    - Isolated nodes are retained.
    - Edges are directed from source_page_id -> target_page_id.
    - Multiple hyperlinks between same page pair become a single directed edge in DiGraph.
    Returns (G: nx.DiGraph, stats: dict).
    """
    G = nx.DiGraph()

    # 1. Fetch successful pages for the session
    pages = (
        Page.query.filter_by(session_id=session_id, crawl_status="success")
        .order_by(Page.id.asc())
        .all()
    )

    for p in pages:
        G.add_node(
            p.id,
            page_id=p.id,
            url=p.url,
            final_url=p.final_url or p.url,
            title=p.title or "(Tanpa Judul)",
            domain=p.domain,
            depth=p.depth,
            status_code=p.status_code,
        )

    # 2. Fetch valid links between crawled pages within the same session
    links = (
        Link.query.filter_by(session_id=session_id)
        .filter(Link.target_page_id.isnot(None))
        .all()
    )

    for l in links:
        # Only add edge if both source and target exist as nodes in the graph
        if l.source_page_id in G and l.target_page_id in G:
            G.add_edge(
                l.source_page_id,
                l.target_page_id,
                anchor_text=l.anchor_text or "",
            )

    stats = calculate_graph_stats(G)
    logger.info(
        f"Built directed graph for session #{session_id}: "
        f"{stats['total_nodes']} nodes, {stats['total_edges']} directed edges."
    )

    return G, stats
