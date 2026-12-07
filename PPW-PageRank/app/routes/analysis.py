import logging
from flask import Blueprint, flash, jsonify, render_template, request
from app.extensions import db
from app.graph.graph_analysis import GraphAnalysis
from app.graph.graph_builder import build_graph_from_session
from app.models import CrawlSession

logger = logging.getLogger(__name__)

analysis_bp = Blueprint("analysis", __name__)


@analysis_bp.route("/analysis", methods=["GET"])
@analysis_bp.route("/analysis/graph", methods=["GET"])
def index():
    """
    Render graph topology and statistical metrics analysis page for a selected crawl session.
    Also supports JSON response if requested via format=json or Accept: application/json.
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

    analysis_data = None

    if selected_session:
        try:
            G, stats = build_graph_from_session(selected_session.id)
            analyzer = GraphAnalysis(G)
            analysis_data = analyzer.get_full_analysis()
        except Exception as e:
            logger.error(f"Gagal melakukan analisis graf untuk sesi #{selected_session.id}: {e}", exc_info=True)
            flash(f"Gagal menganalisis properti graf untuk sesi #{selected_session.id}: {str(e)}", "danger")

    if request.args.get("format") == "json" or request.headers.get("Accept") == "application/json":
        return jsonify({
            "session_id": selected_session.id if selected_session else None,
            "analysis_data": analysis_data,
        })

    return render_template(
        "analysis.html",
        active_page="analysis",
        sessions=sessions,
        selected_session=selected_session,
        analysis_data=analysis_data,
    )
