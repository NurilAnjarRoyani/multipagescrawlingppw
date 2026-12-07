import logging
from sqlalchemy import func
from app.extensions import db
from app.graph.graph_builder import build_graph_from_session
from app.graph.pagerank import calculate_pagerank
from app.models import CrawlSession, Page, PageRankResult

logger = logging.getLogger(__name__)


class PageRankService:
    """
    Coordinates PageRank calculation on crawl session graphs and safe database persistence.
    """

    @staticmethod
    def calculate_and_save(
        session_id: int,
        damping_factor: float = 0.85,
        max_iterations: int = 100,
        tolerance: float = 1e-6,
    ) -> dict:
        """
        Calculate PageRank for a crawl session and save/update the results in MySQL transactionally.
        """
        session_record = db.session.get(CrawlSession, session_id)
        if not session_record:
            raise ValueError(f"Sesi crawling #{session_id} tidak ditemukan.")

        # Build directed graph from successfully crawled pages in this session
        G, stats = build_graph_from_session(session_id)
        if G.number_of_nodes() == 0:
            raise ValueError(f"Sesi #{session_id} tidak memiliki halaman dengan status 'success' untuk dihitung.")

        # Execute PageRank calculation
        calc_result = calculate_pagerank(
            G,
            damping_factor=damping_factor,
            max_iterations=max_iterations,
            tolerance=tolerance,
        )

        ranked_list = calc_result["ranked_list"]
        actual_iterations = calc_result["iterations"]

        # Transactional update: delete existing results for this session, then insert new records
        try:
            # Delete previous results for this session ONLY
            PageRankResult.query.filter_by(session_id=session_id).delete()

            # Insert new PageRank results
            new_records = []
            for item in ranked_list:
                record = PageRankResult(
                    session_id=session_id,
                    page_id=item["page_id"],
                    pagerank_score=item["pagerank_score"],
                    ranking_position=item["ranking_position"],
                    damping_factor=damping_factor,
                    iterations=actual_iterations,
                )
                new_records.append(record)

            db.session.add_all(new_records)
            db.session.commit()
            logger.info(
                f"[Session #{session_id}] Successfully computed and saved {len(new_records)} PageRank scores "
                f"(Iterations: {actual_iterations}, Converged: {calc_result['is_converged']})."
            )
        except Exception as e:
            db.session.rollback()
            logger.error(f"[Session #{session_id}] Error saving PageRank results to MySQL: {e}", exc_info=True)
            raise e

        return {
            "session_id": session_id,
            "calc_result": calc_result,
            "total_saved": len(ranked_list),
        }

    @staticmethod
    def get_results_by_session(session_id: int, limit: int = None, offset: int = None):
        """
        Fetch stored PageRank results for a given session with Page details.
        """
        query = (
            PageRankResult.query.filter_by(session_id=session_id)
            .join(Page, PageRankResult.page_id == Page.id)
            .order_by(PageRankResult.ranking_position.asc())
        )
        if offset is not None:
            query = query.offset(offset)
        if limit is not None:
            query = query.limit(limit)
        return query.all()

    @staticmethod
    def get_top10_by_session(session_id: int):
        """
        Fetch Top 10 highest PageRank results for a session.
        """
        return (
            PageRankResult.query.filter_by(session_id=session_id)
            .join(Page, PageRankResult.page_id == Page.id)
            .order_by(PageRankResult.ranking_position.asc())
            .limit(10)
            .all()
        )

    @staticmethod
    def get_session_summary(session_id: int) -> dict:
        """
        Fetch summary metrics of stored PageRank results for a session.
        """
        first_row = PageRankResult.query.filter_by(session_id=session_id).first()
        if not first_row:
            return None

        total_nodes = PageRankResult.query.filter_by(session_id=session_id).count()
        sum_scores = (
            db.session.query(func.sum(PageRankResult.pagerank_score))
            .filter(PageRankResult.session_id == session_id)
            .scalar()
            or 0.0
        )
        min_score = (
            db.session.query(func.min(PageRankResult.pagerank_score))
            .filter(PageRankResult.session_id == session_id)
            .scalar()
            or 0.0
        )
        max_score = (
            db.session.query(func.max(PageRankResult.pagerank_score))
            .filter(PageRankResult.session_id == session_id)
            .scalar()
            or 0.0
        )

        return {
            "session_id": session_id,
            "total_nodes": total_nodes,
            "damping_factor": first_row.damping_factor,
            "iterations": first_row.iterations,
            "calculated_at": first_row.calculated_at,
            "sum_scores": round(float(sum_scores), 8),
            "min_score": float(min_score),
            "max_score": float(max_score),
        }
