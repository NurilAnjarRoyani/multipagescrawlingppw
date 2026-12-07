import logging
import networkx as nx

logger = logging.getLogger(__name__)


class PageRankCalculator:
    """
    Standard PageRank algorithm implementation using power iteration on NetworkX DiGraph.
    
    Handles:
    - Directed edges
    - Dangling nodes (out-degree = 0) with uniform distribution across all N nodes
    - Nodes with zero in-degree (receive baseline teleportation probability (1-d)/N)
    - Empty graphs (N=0)
    - Single-node graphs (N=1)
    - Disconnected components & graphs without edges (E=0)
    - Real iteration tracking, L1-norm convergence delta, and iteration history.
    """

    def __init__(
        self,
        damping_factor: float = 0.85,
        max_iterations: int = 100,
        tolerance: float = 1e-6,
    ):
        if not (0.0 < damping_factor < 1.0):
            raise ValueError(f"Damping factor harus berada di antara 0 dan 1, diterima: {damping_factor}")
        if max_iterations < 1:
            raise ValueError(f"Max iterations minimal 1, diterima: {max_iterations}")
        if tolerance <= 0.0:
            raise ValueError(f"Tolerance harus lebih besar dari 0, diterima: {tolerance}")

        self.damping_factor = float(damping_factor)
        self.max_iterations = int(max_iterations)
        self.tolerance = float(tolerance)

    def calculate(self, G: nx.DiGraph) -> dict:
        """
        Compute PageRank scores on the directed graph G.
        
        Returns:
        {
            "scores": dict[node_id, float],
            "ranked_list": list[dict],
            "iterations": int,
            "damping_factor": float,
            "tolerance": float,
            "delta": float,
            "is_converged": bool,
            "sum_scores": float,
            "history": list[dict],
            "total_nodes": int,
            "total_edges": int
        }
        """
        N = G.number_of_nodes()
        E = G.number_of_edges()

        # Edge Case 1: Graf kosong
        if N == 0:
            return {
                "scores": {},
                "ranked_list": [],
                "iterations": 0,
                "damping_factor": self.damping_factor,
                "tolerance": self.tolerance,
                "delta": 0.0,
                "is_converged": True,
                "sum_scores": 0.0,
                "history": [],
                "total_nodes": 0,
                "total_edges": 0,
            }

        # Edge Case 2: Graf satu node
        if N == 1:
            node = list(G.nodes())[0]
            scores = {node: 1.0}
            ranked_list = [{
                "page_id": node,
                "ranking_position": 1,
                "pagerank_score": 1.0,
            }]
            return {
                "scores": scores,
                "ranked_list": ranked_list,
                "iterations": 0,
                "damping_factor": self.damping_factor,
                "tolerance": self.tolerance,
                "delta": 0.0,
                "is_converged": True,
                "sum_scores": 1.0,
                "history": [{
                    "iteration": 0,
                    "delta": 0.0,
                    "scores": scores,
                }],
                "total_nodes": 1,
                "total_edges": E,
            }

        # Edge Case 3: Graf tanpa edge (seluruh node terisolasi)
        if E == 0:
            uniform_score = 1.0 / N
            scores = {n: uniform_score for n in sorted(G.nodes())}
            ranked_list = [
                {
                    "page_id": n,
                    "ranking_position": idx + 1,
                    "pagerank_score": uniform_score,
                }
                for idx, n in enumerate(sorted(G.nodes()))
            ]
            return {
                "scores": scores,
                "ranked_list": ranked_list,
                "iterations": 1,
                "damping_factor": self.damping_factor,
                "tolerance": self.tolerance,
                "delta": 0.0,
                "is_converged": True,
                "sum_scores": 1.0,
                "history": [{
                    "iteration": 1,
                    "delta": 0.0,
                    "scores": scores,
                }],
                "total_nodes": N,
                "total_edges": 0,
            }

        # Standard Power Iteration
        alpha = self.damping_factor
        dangling_nodes = [n for n in G if G.out_degree(n) == 0]
        x = dict.fromkeys(G.nodes(), 1.0 / N)
        history = []
        is_converged = False
        last_delta = 0.0
        actual_iterations = 0

        for it in range(1, self.max_iterations + 1):
            xlast = x
            x = dict.fromkeys(xlast.keys(), 0.0)
            danglesum = alpha * sum(xlast[n] for n in dangling_nodes)

            for n in xlast:
                out_deg = G.out_degree(n)
                if out_deg > 0:
                    out_weight = alpha * xlast[n] / out_deg
                    for nbr in G.successors(n):
                        x[nbr] += out_weight
                x[n] += danglesum / N + (1.0 - alpha) / N

            # L1 norm difference
            err = sum(abs(x[n] - xlast[n]) for n in x)
            last_delta = float(err)
            actual_iterations = it

            # Track history (limit detailed per-node scores in history to avoid memory bloating for large N)
            hist_item = {
                "iteration": it,
                "delta": round(float(err), 8),
            }
            if N <= 50:
                hist_item["scores"] = {n: round(float(val), 8) for n, val in x.items()}
            history.append(hist_item)

            if err < self.tolerance:
                is_converged = True
                break

        total_sum = float(sum(x.values()))

        # Sort nodes descending by PageRank score
        sorted_nodes = sorted(x.items(), key=lambda item: item[1], reverse=True)
        ranked_list = []
        for rank, (nid, score) in enumerate(sorted_nodes, start=1):
            node_data = G.nodes.get(nid, {})
            ranked_list.append({
                "page_id": nid,
                "ranking_position": rank,
                "pagerank_score": float(score),
                "url": node_data.get("url", ""),
                "title": node_data.get("title", "(Tanpa Judul)"),
                "domain": node_data.get("domain", ""),
            })

        return {
            "scores": x,
            "ranked_list": ranked_list,
            "iterations": actual_iterations,
            "damping_factor": self.damping_factor,
            "tolerance": self.tolerance,
            "delta": last_delta,
            "is_converged": is_converged,
            "sum_scores": round(total_sum, 8),
            "history": history,
            "total_nodes": N,
            "total_edges": E,
        }


def calculate_pagerank(
    G: nx.DiGraph,
    damping_factor: float = 0.85,
    max_iterations: int = 100,
    tolerance: float = 1e-6,
) -> dict:
    """Helper functional interface to calculate PageRank on DiGraph."""
    calculator = PageRankCalculator(
        damping_factor=damping_factor,
        max_iterations=max_iterations,
        tolerance=tolerance,
    )
    return calculator.calculate(G)
