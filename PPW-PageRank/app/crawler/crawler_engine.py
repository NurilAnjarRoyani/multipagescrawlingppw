from collections import deque
from datetime import datetime
import logging
import time
from sqlalchemy import text
from app.crawler.extractor import Extractor
from app.crawler.fetcher import Fetcher
from app.crawler.robots_checker import RobotsChecker
from app.crawler.url_normalizer import (
    compute_url_hash,
    get_domain,
    normalize_url,
)
from app.extensions import db
from app.models import CrawlLog, CrawlSession, Link, Page
from config import Config

logger = logging.getLogger(__name__)


class CrawlerEngine:
    """
    Breadth-First Search (BFS) Web Crawler Engine.
    Explores hyperlinks starting from a seed URL up to max_pages successful HTML pages.
    Saves sessions, pages, links, and logs to MySQL.
    """

    def __init__(
        self,
        session_id: int,
        start_url: str,
        max_pages: int = 300,
        request_delay: float = None,
        respect_robots: bool = True,
        custom_fetcher: Fetcher = None,
    ):
        self.session_id = session_id
        self.start_url = normalize_url(start_url) or start_url
        self.max_pages = max_pages
        self.request_delay = (
            request_delay
            if request_delay is not None
            else Config.REQUEST_DELAY_SECONDS
        )
        self.respect_robots = respect_robots

        self.fetcher = custom_fetcher or Fetcher()
        self.robots_checker = RobotsChecker() if self.respect_robots else None

        # BFS state
        self.queue: deque[tuple[str, int]] = deque()
        self.visited_hashes: set[str] = set()
        self.queued_hashes: set[str] = set()
        self.crawled_page_ids_by_hash: dict[str, int] = {}

        # Counters
        self.successful_pages = 0
        self.failed_pages = 0
        self.total_discovered = 0
        self.current_url = None
        self.current_index = 0
        self.stop_requested = False
        self.progress_callback = None

    def stop(self):
        """Request the crawler engine to stop gracefully after the current item."""
        self.stop_requested = True

    def log(self, message: str, level: str = "INFO", page_url: str = None):
        """Append log entry to database and application logger."""
        try:
            log_entry = CrawlLog(
                session_id=self.session_id,
                page_url=page_url[:2048] if page_url else None,
                log_level=level,
                message=message,
                created_at=datetime.now(),
            )
            db.session.add(log_entry)
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            logger.error(f"Failed to save crawl log: {e}")

        if level == "ERROR":
            logger.error(f"[Session #{self.session_id}] {message}")
        elif level == "WARNING":
            logger.warning(f"[Session #{self.session_id}] {message}")
        else:
            logger.info(f"[Session #{self.session_id}] {message}")

    def run(self) -> dict:
        """
        Execute BFS crawling loop.
        Returns crawl summary dict.
        """
        session_record = db.session.get(CrawlSession, self.session_id)
        if not session_record:
            raise ValueError(f"CrawlSession #{self.session_id} not found in database.")

        session_record.status = "running"
        session_record.started_at = datetime.now()
        db.session.commit()

        start_hash = compute_url_hash(self.start_url)
        self.queue.append((self.start_url, 0))
        self.queued_hashes.add(start_hash)
        self.total_discovered = 1

        self.log(
            f"Memulai sesi crawling BFS untuk seed URL: {self.start_url} (Batas: {self.max_pages} halaman)",
            level="INFO",
            page_url=self.start_url,
        )

        try:
            while self.queue and self.successful_pages < self.max_pages:
                if self.stop_requested:
                    self.log("Proses crawling dihentikan oleh pengguna.", level="WARNING")
                    break

                current_url, depth = self.queue.popleft()
                url_hash = compute_url_hash(current_url)

                # Skip if already processed in this crawl run
                if url_hash in self.visited_hashes:
                    continue

                self.visited_hashes.add(url_hash)
                self.current_url = current_url
                self.current_index = self.successful_pages + self.failed_pages + 1

                # Notify progress callback of the current link being processed
                if self.progress_callback:
                    try:
                        self.progress_callback({
                            "session_id": self.session_id,
                            "status": "running",
                            "current_url": self.current_url,
                            "current_index": self.current_index,
                            "successful_pages": self.successful_pages,
                            "failed_pages": self.failed_pages,
                            "total_discovered": self.total_discovered,
                        })
                    except Exception:
                        pass

                # 1. Robots.txt Compliance Check
                if self.robots_checker and not self.robots_checker.is_allowed(current_url):
                    self.log(
                        f"Dilewati: Akses ke {current_url} dilarang oleh robots.txt.",
                        level="WARNING",
                        page_url=current_url,
                    )
                    continue

                # 2. Fetch page using Fetcher
                fetch_res = self.fetcher.fetch(current_url)
                final_url = fetch_res.get("final_url") or current_url
                status_code = fetch_res.get("status_code")
                content_type = fetch_res.get("content_type")
                domain = get_domain(final_url) or get_domain(current_url)

                if fetch_res.get("success") and fetch_res.get("html"):
                    html = fetch_res["html"]
                    extracted = Extractor.extract(html, base_url=final_url)
                    title = extracted.get("title") or ""
                    links = extracted.get("links") or []

                    # 3. Save successful page to database
                    page_record = Page(
                        session_id=self.session_id,
                        url=current_url,
                        url_hash=url_hash,
                        final_url=final_url,
                        domain=domain,
                        title=title,
                        status_code=status_code,
                        content_type=content_type,
                        depth=depth,
                        crawl_status="success",
                        error_message=None,
                        crawled_at=datetime.now(),
                    )
                    db.session.add(page_record)
                    db.session.flush()  # Obtain page_record.id

                    self.successful_pages += 1
                    self.crawled_page_ids_by_hash[url_hash] = page_record.id

                    # 4. Process and store discovered outgoing links
                    for link_data in links:
                        target_url = link_data["target_url"]
                        target_hash = link_data["target_url_hash"]
                        anchor_text = link_data["anchor_text"]

                        # Determine if target page has already been crawled
                        target_page_id = self.crawled_page_ids_by_hash.get(target_hash)

                        link_record = Link(
                            session_id=self.session_id,
                            source_page_id=page_record.id,
                            target_url=target_url,
                            target_url_hash=target_hash,
                            target_page_id=target_page_id,
                            anchor_text=anchor_text,
                        )
                        db.session.add(link_record)

                        # Enqueue target URL if not yet visited or queued
                        if target_hash not in self.visited_hashes and target_hash not in self.queued_hashes:
                            self.queue.append((target_url, depth + 1))
                            self.queued_hashes.add(target_hash)
                            self.total_discovered += 1

                    # Update session record live progress in database
                    session_record = db.session.get(CrawlSession, self.session_id)
                    if session_record:
                        session_record.total_crawled = self.successful_pages
                        session_record.total_discovered = self.total_discovered
                        session_record.total_failed = self.failed_pages

                    db.session.commit()

                    if self.progress_callback:
                        try:
                            self.progress_callback({
                                "session_id": self.session_id,
                                "status": "running",
                                "current_url": self.current_url,
                                "current_index": self.current_index,
                                "successful_pages": self.successful_pages,
                                "failed_pages": self.failed_pages,
                                "total_discovered": self.total_discovered,
                            })
                        except Exception:
                            pass

                    self.log(
                        f"Berhasil [{self.successful_pages}/{self.max_pages}]: {current_url} "
                        f"[HTTP {status_code}] & {len(links)} tautan diekstrak.",
                        level="INFO",
                        page_url=current_url,
                    )

                    # Polite request delay
                    if self.request_delay > 0:
                        time.sleep(self.request_delay)

                else:
                    # Page fetch failed or was non-HTML
                    error_msg = fetch_res.get("error_message") or f"HTTP {status_code}"
                    page_record = Page(
                        session_id=self.session_id,
                        url=current_url,
                        url_hash=url_hash,
                        final_url=final_url,
                        domain=domain,
                        title=None,
                        status_code=status_code,
                        content_type=content_type,
                        depth=depth,
                        crawl_status="failed",
                        error_message=error_msg,
                        crawled_at=datetime.now(),
                    )
                    db.session.add(page_record)

                    self.failed_pages += 1

                    # Update session record live progress in database
                    session_record = db.session.get(CrawlSession, self.session_id)
                    if session_record:
                        session_record.total_crawled = self.successful_pages
                        session_record.total_discovered = self.total_discovered
                        session_record.total_failed = self.failed_pages

                    db.session.commit()

                    if self.progress_callback:
                        try:
                            self.progress_callback({
                                "session_id": self.session_id,
                                "status": "running",
                                "current_url": self.current_url,
                                "current_index": self.current_index,
                                "successful_pages": self.successful_pages,
                                "failed_pages": self.failed_pages,
                                "total_discovered": self.total_discovered,
                            })
                        except Exception:
                            pass

                    self.log(
                        f"Gagal mengakses {current_url}: {error_msg}",
                        level="WARNING",
                        page_url=current_url,
                    )

            # 5. Finalize session record immediately so status is 'completed'
            final_status = "cancelled" if self.stop_requested else "completed"
            session_record = db.session.get(CrawlSession, self.session_id)
            if session_record:
                session_record.status = final_status
                session_record.total_discovered = self.total_discovered
                session_record.total_crawled = self.successful_pages
                session_record.total_failed = self.failed_pages
                session_record.finished_at = datetime.now()
                db.session.commit()

            self.log(
                f"Sesi crawling {final_status}: {self.successful_pages} halaman HTML berhasil di-crawl, "
                f"{self.failed_pages} gagal, {self.total_discovered} total ditemukan.",
                level="INFO",
            )

            if self.progress_callback:
                try:
                    self.progress_callback({
                        "session_id": self.session_id,
                        "status": final_status,
                        "current_url": self.current_url,
                        "current_index": self.current_index,
                        "successful_pages": self.successful_pages,
                        "failed_pages": self.failed_pages,
                        "total_discovered": self.total_discovered,
                    })
                except Exception:
                    pass

            # 6. Resolve remaining unresolved target_page_ids in links table
            self._resolve_link_targets()

        except Exception as e:
            db.session.rollback()
            logger.error(f"Fatal error in crawl session #{self.session_id}: {e}", exc_info=True)
            self.log(f"Fatal error crawling: {str(e)}", level="ERROR")

            session_record = db.session.get(CrawlSession, self.session_id)
            if session_record:
                session_record.status = "failed"
                session_record.total_discovered = self.total_discovered
                session_record.total_crawled = self.successful_pages
                session_record.total_failed = self.failed_pages
                session_record.finished_at = datetime.now()
                db.session.commit()

        return {
            "session_id": self.session_id,
            "status": session_record.status if session_record else "failed",
            "total_crawled": self.successful_pages,
            "total_failed": self.failed_pages,
            "total_discovered": self.total_discovered,
        }

    def _resolve_link_targets(self):
        """
        Update target_page_id for links where target page was crawled later in the session.
        Uses efficient SQL UPDATE query.
        """
        try:
            sql = text("""
                UPDATE links l
                JOIN pages p ON p.session_id = l.session_id AND p.url_hash = l.target_url_hash
                SET l.target_page_id = p.id
                WHERE l.session_id = :session_id AND l.target_page_id IS NULL
            """)
            db.session.execute(sql, {"session_id": self.session_id})
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            logger.warning(f"Could not resolve remaining link targets: {e}")
