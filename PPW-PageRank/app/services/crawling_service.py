import logging
import threading
from datetime import datetime
from app.crawler.crawler_engine import CrawlerEngine
from app.crawler.url_normalizer import normalize_url
from app.extensions import db
from app.models import CrawlLog, CrawlSession, Link, Page

logger = logging.getLogger(__name__)

# In-memory dictionary tracking real-time status of active crawler sessions
_active_crawlers: dict[int, dict] = {}


class CrawlingService:
    """Service layer managing web crawl sessions and execution lifecycle."""

    @staticmethod
    def start_crawling(
        start_url: str,
        max_pages: int = 300,
        request_delay: float = None,
        custom_fetcher=None,
    ) -> dict:
        """
        Initialize a new crawl session in MySQL and run the BFS crawler synchronously.
        Returns crawl session summary dict.
        """
        normalized_url = normalize_url(start_url) or start_url

        session_record = CrawlSession(
            start_url=normalized_url,
            max_pages=max_pages,
            total_discovered=0,
            total_crawled=0,
            total_failed=0,
            status="pending",
            started_at=datetime.now(),
        )
        db.session.add(session_record)
        db.session.commit()

        logger.info(f"Created new crawl session #{session_record.id} for {normalized_url}")

        engine = CrawlerEngine(
            session_id=session_record.id,
            start_url=normalized_url,
            max_pages=max_pages,
            request_delay=request_delay,
            custom_fetcher=custom_fetcher,
        )

        _active_crawlers[session_record.id] = {
            "session_id": session_record.id,
            "status": "running",
            "start_url": normalized_url,
            "current_url": normalized_url,
            "current_index": 0,
            "max_pages": max_pages,
            "total_crawled": 0,
            "total_failed": 0,
            "total_discovered": 1,
            "engine": engine,
        }

        def on_progress(p):
            if session_record.id in _active_crawlers:
                _active_crawlers[session_record.id].update({
                    "status": p.get("status", "running"),
                    "current_url": p.get("current_url"),
                    "current_index": p.get("current_index", 0),
                    "total_crawled": p.get("successful_pages", 0),
                    "total_failed": p.get("failed_pages", 0),
                    "total_discovered": p.get("total_discovered", 1),
                })

        engine.progress_callback = on_progress

        try:
            result = engine.run()
            if session_record.id in _active_crawlers:
                _active_crawlers[session_record.id]["status"] = result.get("status", "completed")
            return result
        except Exception as e:
            if session_record.id in _active_crawlers:
                _active_crawlers[session_record.id]["status"] = "failed"
            raise e

    @staticmethod
    def start_crawling_async(
        app,
        start_url: str,
        max_pages: int = 300,
        request_delay: float = None,
    ) -> int:
        """
        Initialize a new crawl session and launch BFS crawling in a background worker thread.
        Returns session_id immediately.
        """
        normalized_url = normalize_url(start_url) or start_url

        session_record = CrawlSession(
            start_url=normalized_url,
            max_pages=max_pages,
            total_discovered=1,
            total_crawled=0,
            total_failed=0,
            status="running",
            started_at=datetime.now(),
        )
        db.session.add(session_record)
        db.session.commit()

        session_id = session_record.id
        logger.info(f"Launched async crawl session #{session_id} for {normalized_url}")

        engine = CrawlerEngine(
            session_id=session_id,
            start_url=normalized_url,
            max_pages=max_pages,
            request_delay=request_delay,
        )

        _active_crawlers[session_id] = {
            "session_id": session_id,
            "status": "running",
            "start_url": normalized_url,
            "current_url": normalized_url,
            "current_index": 1,
            "max_pages": max_pages,
            "total_crawled": 0,
            "total_failed": 0,
            "total_discovered": 1,
            "engine": engine,
        }

        def on_progress(p):
            if session_id in _active_crawlers:
                _active_crawlers[session_id].update({
                    "status": p.get("status", "running"),
                    "current_url": p.get("current_url"),
                    "current_index": p.get("current_index", 0),
                    "total_crawled": p.get("successful_pages", 0),
                    "total_failed": p.get("failed_pages", 0),
                    "total_discovered": p.get("total_discovered", 1),
                })

        engine.progress_callback = on_progress

        def _worker(flask_app, eng, sess_id):
            with flask_app.app_context():
                try:
                    res = eng.run()
                    if sess_id in _active_crawlers:
                        _active_crawlers[sess_id]["status"] = res.get("status", "completed")
                except Exception as ex:
                    logger.error(f"Worker exception in crawl #{sess_id}: {ex}", exc_info=True)
                    if sess_id in _active_crawlers:
                        _active_crawlers[sess_id]["status"] = "failed"
                        _active_crawlers[sess_id]["error"] = str(ex)
                finally:
                    db.session.remove()

        thread = threading.Thread(
            target=_worker,
            args=(app, engine, session_id),
            daemon=True,
            name=f"CrawlWorker-{session_id}",
        )
        thread.start()

        return session_id

    @staticmethod
    def stop_crawling(session_id: int) -> bool:
        """Signal an active crawler engine to halt execution."""
        active = _active_crawlers.get(session_id)
        if active and active.get("engine"):
            active["engine"].stop()
            active["status"] = "cancelling"
            return True
        return False

    @staticmethod
    def get_crawl_status(session_id: int, since_log_id: int = 0) -> dict:
        """
        Retrieve live progress state, current URL, metrics, and new log lines.
        """
        try:
            db.session.expire_all()
        except Exception:
            pass

        active = _active_crawlers.get(session_id)
        session_record = db.session.get(CrawlSession, session_id)

        if not session_record and not active:
            return None

        # Check status from active memory or database
        status = "unknown"
        if active and active.get("status"):
            status = active["status"]
        elif session_record and session_record.status:
            status = session_record.status

        # If database already marked session as terminal, honor the database
        if session_record and session_record.status in ("completed", "failed", "cancelled"):
            status = session_record.status

        max_pages = active["max_pages"] if active else (session_record.max_pages if session_record else 300)
        total_crawled = active["total_crawled"] if active else (session_record.total_crawled if session_record else 0)
        total_failed = active["total_failed"] if active else (session_record.total_failed if session_record else 0)
        total_discovered = active["total_discovered"] if active else (session_record.total_discovered if session_record else 0)
        current_url = active.get("current_url") if active else None
        current_index = active.get("current_index", total_crawled + total_failed) if active else (total_crawled + total_failed)

        # If crawler has reached or exceeded max_pages, guarantee completed status
        if max_pages > 0 and total_crawled >= max_pages and status == "running":
            status = "completed"

        # Count total hyperlinks found in this session
        links_count = Link.query.filter_by(session_id=session_id).count()

        # Query new logs
        log_query = CrawlLog.query.filter_by(session_id=session_id)
        if since_log_id > 0:
            log_query = log_query.filter(CrawlLog.id > since_log_id)
        new_logs = log_query.order_by(CrawlLog.id.asc()).limit(50).all()

        logs_data = []
        for lg in new_logs:
            logs_data.append({
                "id": lg.id,
                "time": lg.created_at.strftime("%H:%M:%S") if lg.created_at else "",
                "level": lg.log_level or "INFO",
                "message": lg.message,
            })

        pct = min(int(round((total_crawled / max_pages) * 100)), 100) if max_pages > 0 else 0

        # If finished and still in active cache, clean up engine reference
        if status in ("completed", "failed", "cancelled") and active:
            active["status"] = status
            if active.get("engine"):
                active["engine"] = None

        return {
            "session_id": session_id,
            "status": status,
            "max_pages": max_pages,
            "total_crawled": total_crawled,
            "total_failed": total_failed,
            "total_discovered": total_discovered,
            "links_count": links_count,
            "current_url": current_url or (session_record.start_url if session_record else ""),
            "current_index": current_index,
            "progress_pct": pct,
            "logs": logs_data,
            "is_active": status == "running",
        }

    @staticmethod
    def get_latest_session_details():
        """Retrieve latest crawl session and its associated metrics."""
        session = CrawlSession.query.order_by(CrawlSession.id.desc()).first()
        if not session:
            return None, [], []

        recent_logs = (
            CrawlLog.query.filter_by(session_id=session.id)
            .order_by(CrawlLog.id.desc())
            .limit(20)
            .all()
        )

        return session, recent_logs
