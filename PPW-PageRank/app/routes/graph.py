import io
from flask import Blueprint, Response, flash, redirect, render_template, request, url_for
from app.extensions import db
from app.graph.adjacency_matrix import build_adjacency_matrix, get_matrix_display_data
from app.graph.graph_builder import build_graph_from_session
from app.graph.graph_visualization import prepare_graph_visualization_data
from app.models import CrawlSession, PageRankResult
from app.services.pagerank_service import PageRankService

graph_bp = Blueprint("graph", __name__)


@graph_bp.route("/graph", methods=["GET"])
def index():
    """Render interactive graph visualization page for a selected crawl session."""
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

    stats = None
    vis_data = None
    pr_summary = None

    if selected_session:
        try:
            G, stats = build_graph_from_session(selected_session.id)

            # Retrieve PageRank results from MySQL to synchronize visual nodes with PageRank
            pr_rows = PageRankResult.query.filter_by(session_id=selected_session.id).all()
            pagerank_data = {}
            if pr_rows:
                for r in pr_rows:
                    pagerank_data[r.page_id] = {
                        "score": float(r.pagerank_score),
                        "rank": int(r.ranking_position),
                    }
                pr_summary = PageRankService.get_session_summary(selected_session.id)

            vis_data = prepare_graph_visualization_data(G, pagerank_data=pagerank_data if pagerank_data else None)
        except Exception as e:
            flash(f"Gagal membentuk graf untuk sesi #{selected_session.id}: {str(e)}", "danger")

    return render_template(
        "graph.html",
        active_page="graph",
        sessions=sessions,
        selected_session=selected_session,
        stats=stats,
        vis_data=vis_data,
        pr_summary=pr_summary,
    )


@graph_bp.route("/graph/adjacency-matrix", methods=["GET"])
@graph_bp.route("/adjacency-matrix", methods=["GET"])
def adjacency_matrix():
    """Render adjacency matrix page for a selected crawl session."""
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

    stats = None
    display_data = None

    if selected_session:
        try:
            G, stats = build_graph_from_session(selected_session.id)
            matrix_np, node_list, _, _ = build_adjacency_matrix(G)
            display_data = get_matrix_display_data(G, matrix_np, node_list, max_display=25)
        except Exception as e:
            flash(f"Gagal membentuk matriks untuk sesi #{selected_session.id}: {str(e)}", "danger")

    return render_template(
        "adjacency_matrix.html",
        active_page="adjacency_matrix",
        sessions=sessions,
        selected_session=selected_session,
        stats=stats,
        display_data=display_data,
    )


@graph_bp.route("/graph/adjacency-matrix/export", methods=["GET"])
@graph_bp.route("/adjacency-matrix/export", methods=["GET"])
def export_adjacency_matrix():
    """Export full N x N adjacency matrix as CSV for a specific crawl session."""
    session_id = request.args.get("session_id", type=int)

    if not session_id:
        latest = CrawlSession.query.order_by(CrawlSession.id.desc()).first()
        if latest:
            session_id = latest.id
        else:
            flash("Belum ada data sesi crawling untuk diekspor.", "warning")
            return redirect(url_for("graph.adjacency_matrix"))

    session_record = db.session.get(CrawlSession, session_id)
    if not session_record:
        flash(f"Sesi #{session_id} tidak ditemukan.", "danger")
        return redirect(url_for("graph.adjacency_matrix"))

    try:
        G, _ = build_graph_from_session(session_record.id)
        if G.number_of_nodes() == 0:
            flash(f"Sesi #{session_id} belum memiliki node halaman untuk dibentuk matriks.", "warning")
            return redirect(url_for("graph.adjacency_matrix", session_id=session_id))

        _, _, _, df = build_adjacency_matrix(G)

        output = io.StringIO()
        df.to_csv(output, index=True)
        output.seek(0)

        filename = f"adjacency_matrix_session_{session_record.id}.csv"
        return Response(
            output.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )
    except Exception as e:
        flash(f"Gagal mengekspor matriks ketetanggaan: {str(e)}", "danger")
        return redirect(url_for("graph.adjacency_matrix", session_id=session_id))
