from urllib.parse import urlparse
from flask import Blueprint, current_app, flash, jsonify, redirect, render_template, request, url_for
from app.extensions import db
from app.models import CrawlLog, CrawlSession, Link
from app.services.crawling_service import CrawlingService

crawling_bp = Blueprint("crawling", __name__)


@crawling_bp.route("/crawling", methods=["GET"])
def index():
    """Render crawling configuration page with active stats, real logs, and history."""
    try:
        sessions = CrawlSession.query.order_by(CrawlSession.id.desc()).limit(10).all()
        latest_session = CrawlSession.query.order_by(CrawlSession.id.desc()).first()

        recent_logs = []
        latest_links_count = 0

        if latest_session:
            recent_logs = (
                CrawlLog.query.filter_by(session_id=latest_session.id)
                .order_by(CrawlLog.id.asc())
                .limit(50)
                .all()
            )
            latest_links_count = Link.query.filter_by(session_id=latest_session.id).count()

    except Exception:
        sessions = []
        latest_session = None
        recent_logs = []
        latest_links_count = 0

    return render_template(
        "crawling.html",
        active_page="crawling",
        sessions=sessions,
        latest_session=latest_session,
        recent_logs=recent_logs,
        latest_links_count=latest_links_count,
        form_data={"start_url": "https://trunojoyo.ac.id/", "max_pages": 300},
    )


@crawling_bp.route("/crawling/start", methods=["POST"])
def start_crawl():
    """
    Validate crawling configuration and execute BFS crawling.
    Supports asynchronous execution via AJAX/JSON or traditional synchronous form submission.
    """
    is_async = (
        request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or request.is_json
        or request.form.get("mode") == "async"
        or "application/json" in request.headers.get("Accept", "")
    )

    if request.is_json:
        data = request.get_json() or {}
        start_url = data.get("start_url", "").strip()
        max_pages_raw = str(data.get("max_pages", "300")).strip()
    else:
        start_url = request.form.get("start_url", "").strip()
        max_pages_raw = request.form.get("max_pages", "300").strip()

    # 1. URL Validation
    parsed = urlparse(start_url)
    if not (parsed.scheme in ("http", "https") and parsed.netloc):
        err_msg = "Format URL awal tidak valid. Harap gunakan skema http:// atau https://."
        if is_async:
            return jsonify({"success": False, "message": err_msg}), 400
        flash(err_msg, "danger")
        return redirect(url_for("crawling.index"))

    # 2. Max pages validation
    try:
        max_pages = int(max_pages_raw)
        if max_pages < 1 or max_pages > 300:
            err_msg = "Batas maksimal halaman harus berada di antara 1 hingga 300 halaman."
            if is_async:
                return jsonify({"success": False, "message": err_msg}), 400
            flash(err_msg, "warning")
            return redirect(url_for("crawling.index"))
    except ValueError:
        err_msg = "Nilai maksimal halaman harus berupa angka bulat positif."
        if is_async:
            return jsonify({"success": False, "message": err_msg}), 400
        flash(err_msg, "danger")
        return redirect(url_for("crawling.index"))

    # 3. Execute Crawler
    if is_async:
        try:
            app = current_app._get_current_object()
            session_id = CrawlingService.start_crawling_async(
                app=app,
                start_url=start_url,
                max_pages=max_pages,
            )
            return jsonify({
                "success": True,
                "session_id": session_id,
                "start_url": start_url,
                "max_pages": max_pages,
                "message": f"Sesi crawling #{session_id} telah dimulai.",
            })
        except Exception as e:
            return jsonify({"success": False, "message": f"Gagal memulai crawling: {str(e)}"}), 500

    # Fallback to synchronous execution for non-AJAX requests (e.g. standard tests)
    try:
        result = CrawlingService.start_crawling(start_url=start_url, max_pages=max_pages)
        flash(
            f"Sesi crawling #{result['session_id']} selesai! "
            f"Berhasil: {result['total_crawled']} halaman HTML, "
            f"Gagal: {result['total_failed']} halaman, "
            f"Total ditemukan: {result['total_discovered']} URL.",
            "success",
        )
    except Exception as e:
        flash(f"Terjadi kesalahan saat menjalankan crawling: {str(e)}", "danger")

    return redirect(url_for("crawling.index"))


@crawling_bp.route("/crawling/status/<int:session_id>", methods=["GET"])
def crawl_status(session_id: int):
    """
    API endpoint returning real-time status, counters, current URL, and recent logs.
    """
    since_id = request.args.get("since_id", 0, type=int)
    data = CrawlingService.get_crawl_status(session_id=session_id, since_log_id=since_id)
    if not data:
        return jsonify({"success": False, "message": f"Sesi #{session_id} tidak ditemukan"}), 404
    data["success"] = True
    return jsonify(data)


@crawling_bp.route("/crawling/stop/<int:session_id>", methods=["POST"])
def stop_crawl(session_id: int):
    """
    API endpoint to stop an active crawl gracefully.
    """
    stopped = CrawlingService.stop_crawling(session_id)
    return jsonify({
        "success": stopped,
        "message": "Permintaan penghentian crawling berhasil dikirim." if stopped else "Sesi tidak sedang berjalan atau tidak ditemukan.",
    })
