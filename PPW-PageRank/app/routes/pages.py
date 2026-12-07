import csv
import io
from flask import Blueprint, Response, flash, redirect, render_template, request, url_for
from app.extensions import db
from app.models import CrawlSession, Link, Page, PageRankResult

pages_bp = Blueprint("pages", __name__)


@pages_bp.route("/pages", methods=["GET"])
def index():
    """List crawled website pages with search and pagination."""
    page = request.args.get("page", 1, type=int)
    search_query = request.args.get("q", "").strip()
    session_id = request.args.get("session_id", type=int)

    query = Page.query

    if session_id:
        query = query.filter_by(session_id=session_id)

    if search_query:
        query = query.filter(
            (Page.url.ilike(f"%{search_query}%"))
            | (Page.title.ilike(f"%{search_query}%"))
            | (Page.domain.ilike(f"%{search_query}%"))
        )

    try:
        pagination = query.order_by(Page.id.asc()).paginate(
            page=page, per_page=20, error_out=False
        )
        pages = pagination.items
    except Exception:
        pagination = None
        pages = []

    return render_template(
        "pages.html",
        active_page="pages",
        pages=pages,
        pagination=pagination,
        search_query=search_query,
    )


@pages_bp.route("/download", methods=["GET"])
def download():
    """Render export and download options page."""
    session_id = request.args.get("session_id", type=int)

    sessions = CrawlSession.query.order_by(CrawlSession.id.desc()).all()
    selected_session = None

    if session_id:
        selected_session = db.session.get(CrawlSession, session_id)
        if not selected_session and sessions:
            selected_session = sessions[0]
    elif sessions:
        selected_session = sessions[0]

    try:
        if selected_session:
            counts = {
                "pages": Page.query.filter_by(session_id=selected_session.id).count(),
                "links": Link.query.filter_by(session_id=selected_session.id).count(),
                "pagerank": PageRankResult.query.filter_by(session_id=selected_session.id).count(),
            }
        else:
            counts = {
                "pages": Page.query.count(),
                "links": Link.query.count(),
                "pagerank": PageRankResult.query.count(),
            }
    except Exception:
        counts = {"pages": 0, "links": 0, "pagerank": 0}

    return render_template(
        "download.html",
        active_page="download",
        sessions=sessions,
        selected_session=selected_session,
        counts=counts,
    )


@pages_bp.route("/download/pages.csv", methods=["GET"])
def export_pages_csv():
    """Export crawled pages as CSV."""
    session_id = request.args.get("session_id", type=int)
    query = Page.query

    if session_id:
        query = query.filter_by(session_id=session_id)

    pages = query.order_by(Page.id.asc()).all()
    if not pages:
        flash("Belum ada data halaman untuk diunduh.", "warning")
        return redirect(url_for("pages.download", session_id=session_id))

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "ID", "Session ID", "URL", "Final URL", "Domain", "Title",
        "Status Code", "Content Type", "Depth", "Crawl Status", "Crawled At",
    ])

    for p in pages:
        writer.writerow([
            p.id, p.session_id, p.url, p.final_url, p.domain, p.title,
            p.status_code, p.content_type, p.depth, p.crawl_status,
            p.crawled_at.isoformat() if p.crawled_at else "",
        ])

    output.seek(0)
    filename = f"crawled_pages_session_{session_id}.csv" if session_id else "crawled_pages.csv"
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment;filename={filename}"},
    )


@pages_bp.route("/download/links.csv", methods=["GET"])
def export_links_csv():
    """Export hyperlinks as CSV."""
    session_id = request.args.get("session_id", type=int)
    query = Link.query

    if session_id:
        query = query.filter_by(session_id=session_id)

    links = query.order_by(Link.id.asc()).all()
    if not links:
        flash("Belum ada data hyperlink untuk diunduh.", "warning")
        return redirect(url_for("pages.download", session_id=session_id))

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "ID", "Session ID", "Source Page ID", "Target URL",
        "Target Page ID", "Anchor Text", "Created At",
    ])

    for l in links:
        writer.writerow([
            l.id, l.session_id, l.source_page_id, l.target_url,
            l.target_page_id, l.anchor_text,
            l.created_at.isoformat() if l.created_at else "",
        ])

    output.seek(0)
    filename = f"hyperlinks_session_{session_id}.csv" if session_id else "hyperlinks.csv"
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment;filename={filename}"},
    )


@pages_bp.route("/download/pagerank.csv", methods=["GET"])
def export_pagerank_csv():
    """Export PageRank results as CSV."""
    session_id = request.args.get("session_id", type=int)
    query = PageRankResult.query

    if session_id:
        query = query.filter_by(session_id=session_id)

    results = query.order_by(PageRankResult.ranking_position.asc()).all()
    if not results:
        flash("Belum ada data skor PageRank untuk diunduh.", "warning")
        return redirect(url_for("pages.download", session_id=session_id))

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Ranking", "Page ID", "URL", "Domain", "PageRank Score",
        "Damping Factor", "Iterations", "Calculated At",
    ])

    for r in results:
        writer.writerow([
            r.ranking_position,
            r.page_id,
            r.page.url if r.page else "",
            r.page.domain if r.page else "",
            f"{r.pagerank_score:.8f}",
            r.damping_factor,
            r.iterations,
            r.calculated_at.isoformat() if r.calculated_at else "",
        ])

    output.seek(0)
    filename = f"pagerank_session_{session_id}.csv" if session_id else "pagerank_results.csv"
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment;filename={filename}"},
    )


@pages_bp.route("/download/top10.csv", methods=["GET"])
def export_top10_csv():
    """Export Top 10 PageRank results as CSV."""
    session_id = request.args.get("session_id", type=int)
    query = PageRankResult.query

    if session_id:
        query = query.filter_by(session_id=session_id)

    results = query.order_by(PageRankResult.ranking_position.asc()).limit(10).all()
    if not results:
        flash("Belum ada data skor PageRank untuk diunduh.", "warning")
        return redirect(url_for("pages.download", session_id=session_id))

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Ranking", "Page ID", "URL", "Domain", "PageRank Score",
        "Damping Factor", "Iterations", "Calculated At",
    ])

    for r in results:
        writer.writerow([
            r.ranking_position,
            r.page_id,
            r.page.url if r.page else "",
            r.page.domain if r.page else "",
            f"{r.pagerank_score:.8f}",
            r.damping_factor,
            r.iterations,
            r.calculated_at.isoformat() if r.calculated_at else "",
        ])

    output.seek(0)
    filename = f"top10_pagerank_session_{session_id}.csv" if session_id else "top10_pagerank.csv"
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment;filename={filename}"},
    )
