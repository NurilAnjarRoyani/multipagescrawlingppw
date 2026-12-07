from datetime import datetime
from sqlalchemy import BigInteger, Column, DateTime, Enum, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from app.extensions import db


class Page(db.Model):
    __tablename__ = "pages"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    session_id = Column(
        BigInteger,
        ForeignKey("crawl_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    url = Column(String(2048), nullable=False)
    url_hash = Column(String(64), nullable=False)
    final_url = Column(String(2048), nullable=True)
    domain = Column(String(255), nullable=False)
    title = Column(Text, nullable=True)
    status_code = Column(Integer, nullable=True)
    content_type = Column(String(255), nullable=True)
    depth = Column(Integer, default=0)
    crawl_status = Column(
        Enum("pending", "success", "failed", "skipped", name="page_crawl_status"),
        default="pending",
    )
    error_message = Column(Text, nullable=True)
    crawled_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.current_timestamp())

    __table_args__ = (
        UniqueConstraint("session_id", "url_hash", name="unique_session_url"),
        Index("idx_pages_domain", "domain"),
        Index("idx_pages_status", "crawl_status"),
        Index("idx_pages_session", "session_id"),
    )

    # Relationships
    outgoing_links = db.relationship(
        "Link",
        foreign_keys="Link.source_page_id",
        backref="source_page",
        lazy="dynamic",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    incoming_links = db.relationship(
        "Link",
        foreign_keys="Link.target_page_id",
        backref="target_page",
        lazy="dynamic",
    )
    pagerank_result = db.relationship(
        "PageRankResult",
        backref="page",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def to_dict(self):
        return {
            "id": self.id,
            "session_id": self.session_id,
            "url": self.url,
            "url_hash": self.url_hash,
            "final_url": self.final_url,
            "domain": self.domain,
            "title": self.title,
            "status_code": self.status_code,
            "content_type": self.content_type,
            "depth": self.depth,
            "crawl_status": self.crawl_status,
            "error_message": self.error_message,
            "crawled_at": self.crawled_at.isoformat() if self.crawled_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self):
        return f"<Page id={self.id} url={self.url[:50]} status={self.crawl_status}>"
