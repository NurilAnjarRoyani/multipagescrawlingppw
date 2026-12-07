import csv
import io
import logging
from flask import Blueprint, Response, flash, jsonify, redirect, render_template, request, url_for
from app.extensions import db
from app.graph.graph_builder import build_graph_from_session
from app.models import CrawlSession, Page, PageRankResult
from app.services.pagerank_service import PageRankService

logger = logging.getLogger(__name__)

pagerank_bp = Blueprint("pagerank", __name__)


@pagerank_bp.route("/pagerank", methods=["GET"])
def index():
    """
    Render PageRank configuration and analysis page for a selected crawl session.
    """
    session_id = request.args.get("session_id", type=int)

    sessions = CrawlSession.query.order_by(CrawlSession.id.desc()).all()
    selected_session = None

    if session_id:
        selected_session = db.session.get(CrawlSession, session_id)
        if not selected_session and sessions:
            flash(f"Sesi #{session_id} tidak ditemukan. Menampilkan sesi terbaru.", "warning")
            selected_session = sessions[0]
    elif sessions:
        selected_session = sessions[0]

    results = []
    summary = None
    graph_stats = None

    if selected_session:
        # Check if results exist in MySQL
        results = PageRankService.get_results_by_session(selected_session.id)
        summary = PageRankService.get_session_summary(selected_session.id)

        # Get graph statistics for node/edge counts
        try:
            G, stats = build_graph_from_session(selected_session.id)
            graph_stats = stats
        except Exception:
            graph_stats = None

    # Handle JSON API request
    if request.args.get("format") == "json" or request.headers.get("Accept") == "application/json":
        return jsonify({
            "session_id": selected_session.id if selected_session else None,
            "summary": {
                k: v for k, v in (summary or {}).items() if k != "calculated_at"
            } if summary else None,
            "total_results": len(results),
            "results": [
                {
                    "ranking": r.ranking_position,
                    "page_id": r.page_id,
                    "url": r.page.url if r.page else "",
                    "domain": r.page.domain if r.page else "",
                    "score": r.pagerank_score,
                }
                for r in results
            ],
        })

    return render_template(
        "pagerank.html",
        active_page="pagerank",
        sessions=sessions,
        selected_session=selected_session,
        results=results,
        summary=summary,
        graph_stats=graph_stats,
    )


@pagerank_bp.route("/pagerank/calculate", methods=["POST"])
def calculate():
    """
    Execute PageRank power iteration calculation on the directed graph of the selected crawl session,
    and persist results safely in MySQL.
    """
    session_id_raw = request.form.get("session_id", "").strip()
    damping_factor_raw = request.form.get("damping_factor", "0.85").strip()
    max_iter_raw = request.form.get("max_iterations", "100").strip()
    tolerance_raw = request.form.get("tolerance", "0.000001").strip()

    try:
        damping_factor = float(damping_factor_raw)
        max_iterations = int(max_iter_raw)
        tolerance = float(tolerance_raw)
    except ValueError:
        flash("Format parameter PageRank tidak valid. Pastikan semua input berupa angka yang valid.", "danger")
        return redirect(url_for("pagerank.index"))

    if not session_id_raw:
        latest = CrawlSession.query.order_by(CrawlSession.id.desc()).first()
        if latest:
            session_id = latest.id
        else:
            flash("Silakan pilih sesi crawling yang akan dihitung nilai PageRank-nya.", "warning")
            return redirect(url_for("pagerank.index"))
    else:
        try:
            session_id = int(session_id_raw)
        except ValueError:
            flash("Format session_id tidak valid.", "danger")
            return redirect(url_for("pagerank.index"))

    if not (0 < damping_factor < 1):
        flash("Damping factor harus bernilai antara 0 dan 1 (contoh: 0.85).", "warning")
        return redirect(url_for("pagerank.index", session_id=session_id))

    if max_iterations < 1 or max_iterations > 1000:
        flash("Maksimal iterasi harus bernilai antara 1 hingga 1000.", "warning")
        return redirect(url_for("pagerank.index", session_id=session_id))

    if tolerance <= 0:
        flash("Batas konvergensi (tolerance) harus lebih besar dari 0.", "warning")
        return redirect(url_for("pagerank.index", session_id=session_id))

    try:
        calc_output = PageRankService.calculate_and_save(
            session_id=session_id,
            damping_factor=damping_factor,
            max_iterations=max_iterations,
            tolerance=tolerance,
        )

        res = calc_output["calc_result"]
        conv_status = "konvergen" if res["is_converged"] else "mencapai batas maksimum iterasi"
        flash(
            f"Perhitungan PageRank untuk Sesi #{session_id} berhasil disimpan! "
            f"Total {calc_output['total_saved']} halaman ({res['iterations']} iterasi, status: {conv_status}).",
            "success",
        )
    except Exception as e:
        logger.error(f"Gagal menghitung PageRank untuk Sesi #{session_id}: {e}", exc_info=True)
        flash(f"Gagal menghitung PageRank: {str(e)}", "danger")

    return redirect(url_for("pagerank.index", session_id=session_id))


@pagerank_bp.route("/top-ranking", methods=["GET"])
@pagerank_bp.route("/pagerank/top10", methods=["GET"])
def top10():
    """
    Render Top 10 ranked websites by PageRank score for a selected crawl session.
    """
    session_id = request.args.get("session_id", type=int)

    sessions = CrawlSession.query.order_by(CrawlSession.id.desc()).all()
    selected_session = None

    if session_id:
        selected_session = db.session.get(CrawlSession, session_id)
        if not selected_session and sessions:
            flash(f"Sesi #{session_id} tidak ditemukan. Menampilkan sesi terbaru.", "warning")
            selected_session = sessions[0]
    elif sessions:
        selected_session = sessions[0]

    top_10 = []
    summary = None

    if selected_session:
        top_10 = PageRankService.get_top10_by_session(selected_session.id)
        summary = PageRankService.get_session_summary(selected_session.id)

    # JSON API support
    if request.args.get("format") == "json" or request.headers.get("Accept") == "application/json":
        return jsonify({
            "session_id": selected_session.id if selected_session else None,
            "total_top": len(top_10),
            "top_10": [
                {
                    "rank": r.ranking_position,
                    "page_id": r.page_id,
                    "url": r.page.url if r.page else "",
                    "domain": r.page.domain if r.page else "",
                    "title": r.page.title if r.page else "",
                    "score": r.pagerank_score,
                }
                for r in top_10
            ],
        })

    return render_template(
        "top_ranking.html",
        active_page="top10",
        sessions=sessions,
        selected_session=selected_session,
        top_10=top_10,
        summary=summary,
    )


@pagerank_bp.route("/pagerank/export.csv", methods=["GET"])
def export_pagerank_csv():
    """Export PageRank results for a specific session as CSV."""
    session_id = request.args.get("session_id", type=int)

    if not session_id:
        latest = CrawlSession.query.order_by(CrawlSession.id.desc()).first()
        if latest:
            session_id = latest.id
        else:
            flash("Belum ada data sesi crawling untuk diekspor.", "warning")
            return redirect(url_for("pagerank.index"))

    results = PageRankService.get_results_by_session(session_id)
    if not results:
        flash(f"Belum ada hasil PageRank untuk sesi #{session_id}.", "warning")
        return redirect(url_for("pagerank.index", session_id=session_id))

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Ranking",
        "Page ID",
        "URL",
        "Domain",
        "Page Title",
        "PageRank Score",
        "Damping Factor",
        "Iterations",
        "Calculated At",
    ])

    for r in results:
        writer.writerow([
            r.ranking_position,
            r.page_id,
            r.page.url if r.page else "",
            r.page.domain if r.page else "",
            r.page.title if r.page else "",
            f"{r.pagerank_score:.8f}",
            r.damping_factor,
            r.iterations,
            r.calculated_at.isoformat() if r.calculated_at else "",
        ])

    output.seek(0)
    filename = f"pagerank_session_{session_id}.csv"
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment;filename={filename}"},
    )


@pagerank_bp.route("/pagerank/top10/export.csv", methods=["GET"])
def export_top10_csv():
    """Export Top 10 PageRank results for a specific session as CSV."""
    session_id = request.args.get("session_id", type=int)

    if not session_id:
        latest = CrawlSession.query.order_by(CrawlSession.id.desc()).first()
        if latest:
            session_id = latest.id
        else:
            flash("Belum ada data sesi crawling untuk diekspor.", "warning")
            return redirect(url_for("pagerank.top10"))

    top_10 = PageRankService.get_top10_by_session(session_id)
    if not top_10:
        flash(f"Belum ada hasil PageRank untuk sesi #{session_id}.", "warning")
        return redirect(url_for("pagerank.top10", session_id=session_id))

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Ranking",
        "Page ID",
        "URL",
        "Domain",
        "Page Title",
        "PageRank Score",
        "Calculated At",
    ])

    for r in top_10:
        writer.writerow([
            r.ranking_position,
            r.page_id,
            r.page.url if r.page else "",
            r.page.domain if r.page else "",
            r.page.title if r.page else "",
            f"{r.pagerank_score:.8f}",
            r.calculated_at.isoformat() if r.calculated_at else "",
        ])

    output.seek(0)
    filename = f"top10_pagerank_session_{session_id}.csv"
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment;filename={filename}"},
    )
