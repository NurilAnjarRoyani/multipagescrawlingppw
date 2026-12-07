from flask import Blueprint, render_template
from sqlalchemy import func
from app.extensions import db
from app.models import CrawlSession, Page, Link, PageRankResult

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/")
@dashboard_bp.route("/dashboard")
def index():
    """Render main dashboard with live statistics from MySQL."""
    try:
        total_sessions = CrawlSession.query.count()
        # Sum discovered from sessions or count discovered pages
        total_discovered = (
            db.session.query(func.coalesce(func.sum(CrawlSession.total_discovered), 0)).scalar()
            or Page.query.count()
        )
        total_crawled = Page.query.filter_by(crawl_status="success").count()
        total_failed = Page.query.filter_by(crawl_status="failed").count()
        total_links = Link.query.count()
        total_pagerank = PageRankResult.query.count()

        latest_session = CrawlSession.query.order_by(CrawlSession.id.desc()).first()

        # Retrieve top 5 PageRank results if available
        top_pagerank = []
        if total_pagerank > 0:
            query = PageRankResult.query
            if latest_session:
                query = query.filter_by(session_id=latest_session.id)
            top_pagerank = query.order_by(PageRankResult.ranking_position.asc()).limit(5).all()

        stats = {
            "total_sessions": total_sessions,
            "total_discovered": total_discovered,
            "total_crawled": total_crawled,
            "total_failed": total_failed,
            "total_links": total_links,
            "total_pagerank": total_pagerank,
        }
    except Exception as e:
        # Fallback to zero stats on any database retrieval error
        stats = {
            "total_sessions": 0,
            "total_discovered": 0,
            "total_crawled": 0,
            "total_failed": 0,
            "total_links": 0,
            "total_pagerank": 0,
        }
        latest_session = None
        top_pagerank = []

    return render_template(
        "dashboard.html",
        active_page="dashboard",
        stats=stats,
        latest_session=latest_session,
        top_pagerank=top_pagerank,
    )
