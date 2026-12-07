import sys
import os

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import test_db
import test_routes
import test_crawler
import test_graph
import test_graph_analysis
import test_pagerank


def test_database():
    """Test MySQL database connection and all 5 SQLAlchemy models."""
    assert test_db.run_test() is True


def test_routes_and_templates():
    """Test all system routes and form validations."""
    assert test_routes.run_tests() is True


def test_web_crawler():
    """Test URL normalizer, SSRF filter, extractor, and BFS crawler engine."""
    assert test_crawler.run_tests() is True


def test_graph_and_adjacency_matrix():
    """Test directed graph builder, adjacency matrix N x N, and CSV export."""
    assert test_graph.run_tests() is True


def test_graph_analysis_metrics():
    """Test degree distribution, clustering, SCC, shortest path, and density."""
    assert test_graph_analysis.run_tests() is True


def test_pagerank_and_top10():
    """Test PageRank power iteration, convergence, MySQL persistence, and Top 10."""
    assert test_pagerank.run_tests() is True
