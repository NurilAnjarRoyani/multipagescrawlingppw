from app.extensions import db
from app.models import CrawlSession, Page, Link, PageRankResult, CrawlLog


class Repository:
    """Base repository for common database query operations."""

    @staticmethod
    def get_latest_session():
        """Retrieve the most recent crawl session."""
        return CrawlSession.query.order_by(CrawlSession.id.desc()).first()

    @staticmethod
    def get_all_sessions(limit=50):
        """Retrieve all crawl sessions ordered by latest first."""
        return CrawlSession.query.order_by(CrawlSession.id.desc()).limit(limit).all()

    @staticmethod
    def get_session_by_id(session_id):
        """Retrieve a specific crawl session by ID."""
        return db.session.get(CrawlSession, session_id)

    @staticmethod
    def get_pages_by_session(session_id, page=1, per_page=50, search=None):
        """Retrieve paginated pages for a session with optional URL/title search."""
        query = Page.query.filter_by(session_id=session_id)
        if search:
            query = query.filter(
                (Page.url.ilike(f"%{search}%")) | (Page.title.ilike(f"%{search}%"))
            )
        return query.order_by(Page.id.asc()).paginate(page=page, per_page=per_page, error_out=False)

    @staticmethod
    def get_top_pagerank(session_id, limit=10):
        """Retrieve top N pages by PageRank score for a given session."""
        return (
            PageRankResult.query.filter_by(session_id=session_id)
            .order_by(PageRankResult.ranking_position.asc())
            .limit(limit)
            .all()
        )
