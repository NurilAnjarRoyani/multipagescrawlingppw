from datetime import datetime
from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from app.extensions import db


class Link(db.Model):
    __tablename__ = "links"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    session_id = Column(
        BigInteger,
        ForeignKey("crawl_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_page_id = Column(
        BigInteger,
        ForeignKey("pages.id", ondelete="CASCADE"),
        nullable=False,
    )
    target_url = Column(String(2048), nullable=False)
    target_url_hash = Column(String(64), nullable=False)
    target_page_id = Column(
        BigInteger,
        ForeignKey("pages.id", ondelete="SET NULL"),
        nullable=True,
    )
    anchor_text = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.current_timestamp())

    __table_args__ = (
        UniqueConstraint(
            "session_id", "source_page_id", "target_url_hash", name="unique_page_link"
        ),
        Index("idx_links_source", "source_page_id"),
        Index("idx_links_target", "target_page_id"),
        Index("idx_links_session", "session_id"),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "session_id": self.session_id,
            "source_page_id": self.source_page_id,
            "target_url": self.target_url,
            "target_url_hash": self.target_url_hash,
            "target_page_id": self.target_page_id,
            "anchor_text": self.anchor_text,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self):
        return f"<Link id={self.id} source={self.source_page_id} -> target_page={self.target_page_id}>"
