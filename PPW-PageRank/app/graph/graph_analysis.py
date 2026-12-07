import logging
from collections import Counter
import networkx as nx
import numpy as np

logger = logging.getLogger(__name__)


class GraphAnalysis:
    """
    Comprehensive topology and network properties analyzer for Directed Graphs (DiGraph).
    Computes degree distributions, clustering coefficients, strongly connected components,
    average shortest path length on the largest SCC, network density, and per-node structural metrics.
    """

    def __init__(self, G: nx.DiGraph):
        self.G = G
        self.num_nodes = G.number_of_nodes()
        self.num_edges = G.number_of_edges()

    def get_degree_distribution(self, degree_type: str = "in") -> dict:
        """
        Compute frequency and percentage distribution for node degrees.
        degree_type: 'in', 'out', or 'total'.
        Returns:
        {
            "degree_type": str,
            "labels": list[int],       # Sorted degree values (x-axis)
            "frequencies": list[int],  # Node count per degree (y-axis)
            "percentages": list[float] # Percentage of nodes
        }
        """
        if self.num_nodes == 0:
            return {
                "degree_type": degree_type,
                "labels": [],
                "frequencies": [],
                "percentages": [],
            }

        if degree_type == "in":
            degrees = [deg for _, deg in self.G.in_degree()]
        elif degree_type == "out":
            degrees = [deg for _, deg in self.G.out_degree()]
        else:  # total
            degrees = [
                self.G.in_degree(n) + self.G.out_degree(n) for n in self.G.nodes()
            ]

        counts = Counter(degrees)
        sorted_degrees = sorted(counts.keys())
        frequencies = [counts[d] for d in sorted_degrees]
        percentages = [round((counts[d] / self.num_nodes) * 100.0, 2) for d in sorted_degrees]

        return {
            "degree_type": degree_type,
            "labels": sorted_degrees,
            "frequencies": frequencies,
            "percentages": percentages,
        }

    def get_average_degrees(self) -> dict:
        """
        Compute average in-degree, out-degree, and total degree.
        In directed graphs:
        Avg In-Degree = E / N
        Avg Out-Degree = E / N
        Avg Total Degree = 2E / N
        """
        if self.num_nodes == 0:
            return {
                "avg_in_degree": 0.0,
                "avg_out_degree": 0.0,
                "avg_total_degree": 0.0,
            }

        avg_in = float(self.num_edges) / self.num_nodes
        avg_out = float(self.num_edges) / self.num_nodes
        avg_total = (2.0 * self.num_edges) / self.num_nodes

        return {
            "avg_in_degree": avg_in,
            "avg_out_degree": avg_out,
            "avg_total_degree": avg_total,
        }

    def get_clustering_coefficients(self) -> tuple[float, dict[int, float], list[dict]]:
        """
        Compute clustering coefficients for the directed graph using NetworkX.
        Returns:
        (
            avg_clustering: float,
            node_clustering_dict: dict[node_id, float],
            top_clustering_nodes: list[dict]
        )
        """
        if self.num_nodes == 0:
            return 0.0, {}, []

        try:
            clustering_dict = nx.clustering(self.G)
        except Exception as e:
            logger.warning(f"Error computing directed clustering: {e}")
            clustering_dict = {n: 0.0 for n in self.G.nodes()}

        avg_clustering = (
            float(np.mean(list(clustering_dict.values()))) if clustering_dict else 0.0
        )

        # Get top 10 nodes with highest clustering coefficient
        sorted_nodes = sorted(
            clustering_dict.items(), key=lambda item: item[1], reverse=True
        )
        top_clustering = []
        for nid, coeff in sorted_nodes[:10]:
            node_data = self.G.nodes.get(nid, {})
            top_clustering.append({
                "page_id": nid,
                "url": node_data.get("url", ""),
                "title": node_data.get("title", "(Tanpa Judul)"),
                "domain": node_data.get("domain", ""),
                "clustering": round(coeff, 4),
            })

        return round(avg_clustering, 4), clustering_dict, top_clustering

    def get_scc_and_shortest_path(self) -> dict:
        """
        Analyze Strongly Connected Components (SCC) and average shortest path length.
        Web crawl graphs are rarely completely strongly connected.
        Hence, shortest path is computed on the Largest SCC if size > 1.
        """
        if self.num_nodes == 0:
            return {
                "is_strongly_connected": False,
                "num_scc": 0,
                "largest_scc_size": 0,
                "largest_scc_pct": 0.0,
                "avg_shortest_path": None,
                "note": "Graf kosong tidak memiliki komponen keterhubungan.",
            }

        sccs = list(nx.strongly_connected_components(self.G))
        num_scc = len(sccs)
        is_strongly_connected = (num_scc == 1 and self.num_nodes > 0)

        largest_scc = max(sccs, key=len) if sccs else set()
        largest_scc_size = len(largest_scc)
        largest_scc_pct = round((largest_scc_size / self.num_nodes) * 100.0, 2)

        avg_shortest_path = None
        note = ""

        if largest_scc_size > 1:
            try:
                subG = self.G.subgraph(largest_scc)
                avg_shortest_path = round(float(nx.average_shortest_path_length(subG)), 4)
                if is_strongly_connected:
                    note = "Dihitung pada seluruh graf (seluruh node saling terhubung kuat)."
                else:
                    note = f"Dihitung pada Largest SCC ({largest_scc_size} node, {largest_scc_pct}% dari graf)."
            except Exception as e:
                logger.warning(f"Error computing average shortest path on largest SCC: {e}")
                avg_shortest_path = None
                note = f"Terjadi kesalahan saat komputasi lintasan terpendek: {e}"
        else:
            avg_shortest_path = None
            note = "Tidak terdapat siklus terhubung kuat dengan lebih dari 1 node."

        return {
            "is_strongly_connected": is_strongly_connected,
            "num_scc": num_scc,
            "largest_scc_size": largest_scc_size,
            "largest_scc_pct": largest_scc_pct,
            "avg_shortest_path": avg_shortest_path,
            "note": note,
        }

    def get_network_density(self) -> tuple[float, float, str]:
        """
        Calculate network density using NetworkX.
        Returns (density_decimal, density_percent, explanation).
        For simple directed graph: D = E / (N * (N - 1))
        """
        if self.num_nodes <= 1:
            return 0.0, 0.0, "Node <= 1, density bernilai 0."

        density = float(nx.density(self.G))
        density_pct = round(density * 100.0, 4)

        has_self_loops = any(u == v for u, v in self.G.edges())
        if has_self_loops:
            explanation = "Graf mengandung self-loop; densitas dihitung dengan memperhitungkan loop berarah."
        else:
            explanation = "Dihitung dengan formula standar graf berarah sederhana E / (N * (N - 1))."

        return round(density, 6), density_pct, explanation

    def get_per_node_analysis(self, clustering_dict: dict = None) -> list[dict]:
        """
        Generate detailed per-node topological analysis metrics.
        Returns list of dicts with in-degree, out-degree, total-degree, and clustering coefficient.
        """
        if self.num_nodes == 0:
            return []

        if clustering_dict is None:
            try:
                clustering_dict = nx.clustering(self.G)
            except Exception:
                clustering_dict = {}

        in_deg = dict(self.G.in_degree())
        out_deg = dict(self.G.out_degree())

        nodes_table = []
        for nid in sorted(self.G.nodes()):
            data = self.G.nodes[nid]
            i_deg = in_deg.get(nid, 0)
            o_deg = out_deg.get(nid, 0)
            tot_deg = i_deg + o_deg
            clust = round(clustering_dict.get(nid, 0.0), 4)

            nodes_table.append({
                "page_id": nid,
                "url": data.get("url", ""),
                "title": data.get("title", "(Tanpa Judul)"),
                "domain": data.get("domain", ""),
                "depth": data.get("depth", 0),
                "in_degree": i_deg,
                "out_degree": o_deg,
                "total_degree": tot_deg,
                "clustering": clust,
            })

        # Default order: total degree descending, then in-degree descending
        nodes_table.sort(key=lambda x: (x["total_degree"], x["in_degree"]), reverse=True)
        return nodes_table

    def get_full_analysis(self) -> dict:
        """Compile complete analytical report for template rendering."""
        avg_deg = self.get_average_degrees()
        dist_in = self.get_degree_distribution("in")
        dist_out = self.get_degree_distribution("out")
        dist_tot = self.get_degree_distribution("total")
        avg_clust, clust_dict, top_clust = self.get_clustering_coefficients()
        scc_info = self.get_scc_and_shortest_path()
        density_val, density_pct, density_note = self.get_network_density()
        node_table = self.get_per_node_analysis(clust_dict)

        # Isolated nodes count
        isolated_nodes = sum(
            1 for n in self.G.nodes() if self.G.in_degree(n) == 0 and self.G.out_degree(n) == 0
        )

        return {
            "total_nodes": self.num_nodes,
            "total_edges": self.num_edges,
            "isolated_nodes": isolated_nodes,
            "avg_in_degree": round(avg_deg["avg_in_degree"], 2),
            "avg_out_degree": round(avg_deg["avg_out_degree"], 2),
            "avg_total_degree": round(avg_deg["avg_total_degree"], 2),
            "density": density_val,
            "density_percent": density_pct,
            "density_note": density_note,
            "avg_clustering": avg_clust,
            "top_clustering": top_clust,
            "scc": scc_info,
            "distributions": {
                "in_degree": dist_in,
                "out_degree": dist_out,
                "total_degree": dist_tot,
            },
            "node_table": node_table,
        }
