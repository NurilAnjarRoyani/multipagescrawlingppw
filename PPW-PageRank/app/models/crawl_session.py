from datetime import datetime
from sqlalchemy import BigInteger, Column, DateTime, Enum, Integer, String, func
from app.extensions import db


class CrawlSession(db.Model):
    __tablename__ = "crawl_sessions"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    start_url = Column(String(2048), nullable=False)
    max_pages = Column(Integer, nullable=False, default=300)
    total_discovered = Column(Integer, default=0)
    total_crawled = Column(Integer, default=0)
    total_failed = Column(Integer, default=0)
    status = Column(
        Enum("pending", "running", "completed", "failed", "cancelled", name="session_status"),
        default="pending",
    )
    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.current_timestamp())

    # Relationships
    pages = db.relationship(
        "Page",
        backref="session",
        lazy="dynamic",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    links = db.relationship(
        "Link",
        backref="session",
        lazy="dynamic",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    pagerank_results = db.relationship(
        "PageRankResult",
        backref="session",
        lazy="dynamic",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    crawl_logs = db.relationship(
        "CrawlLog",
        backref="session",
        lazy="dynamic",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def to_dict(self):
        return {
            "id": self.id,
            "start_url": self.start_url,
            "max_pages": self.max_pages,
            "total_discovered": self.total_discovered,
            "total_crawled": self.total_crawled,
            "total_failed": self.total_failed,
            "status": self.status,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "finished_at": self.finished_at.isoformat() if self.finished_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self):
        return f"<CrawlSession id={self.id} status={self.status} crawled={self.total_crawled}>"
