import logging
import networkx as nx
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


def build_adjacency_matrix(
    G: nx.DiGraph,
) -> tuple[np.ndarray, list[int], dict[int, int], pd.DataFrame]:
    """
    Construct an N x N binary adjacency matrix from a directed graph.
    - Rows represent source nodes (u).
    - Columns represent target nodes (v).
    - M[i, j] = 1 if directed edge (u -> v) exists, otherwise 0.
    - Diagonal is 1 only if self-loop exists.
    - Preserves directed graph properties (non-symmetric).
    Returns (matrix_np, node_list, node_to_idx, df).
    """
    num_nodes = G.number_of_nodes()

    if num_nodes == 0:
        empty_matrix = np.zeros((0, 0), dtype=int)
        empty_df = pd.DataFrame()
        return empty_matrix, [], {}, empty_df

    # Sort node IDs consistently
    node_list = sorted(list(G.nodes()))
    node_to_idx = {node_id: idx for idx, node_id in enumerate(node_list)}

    # Initialize N x N binary zero matrix
    matrix_np = np.zeros((num_nodes, num_nodes), dtype=int)

    # Populate directed edges
    for u, v in G.edges():
        if u in node_to_idx and v in node_to_idx:
            row = node_to_idx[u]
            col = node_to_idx[v]
            matrix_np[row, col] = 1

    # Build node labels for DataFrame
    # Format: "#<page_id> - <url>" or "<url>"
    node_labels = []
    for nid in node_list:
        url = G.nodes[nid].get("url", f"page_{nid}")
        node_labels.append(f"#{nid} {url}")

    # Create Pandas DataFrame with consistent row and column labels
    df = pd.DataFrame(matrix_np, index=node_labels, columns=node_labels)

    return matrix_np, node_list, node_to_idx, df


def get_matrix_display_data(
    G: nx.DiGraph,
    matrix_np: np.ndarray,
    node_list: list[int],
    max_display: int = 25,
) -> dict:
    """
    Prepare a windowed slice of the adjacency matrix for clean web table rendering.
    Avoids overloading the browser DOM when N is up to 300.
    """
    n = len(node_list)
    limit = min(n, max_display)

    nodes_info = []
    for idx, nid in enumerate(node_list[:limit]):
        data = G.nodes[nid]
        nodes_info.append({
            "index": idx,
            "page_id": nid,
            "url": data.get("url", ""),
            "title": data.get("title", "(Tanpa Judul)"),
            "domain": data.get("domain", ""),
        })

    # Slice matrix
    preview_matrix = matrix_np[:limit, :limit].tolist() if n > 0 else []

    return {
        "total_nodes": n,
        "displayed_nodes": limit,
        "is_truncated": n > limit,
        "nodes_info": nodes_info,
        "matrix_slice": preview_matrix,
    }
