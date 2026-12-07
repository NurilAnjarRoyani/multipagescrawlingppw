from datetime import datetime
from sqlalchemy import BigInteger, Column, DateTime, Float, ForeignKey, Index, Integer, UniqueConstraint, func
from app.extensions import db


class PageRankResult(db.Model):
    __tablename__ = "pagerank_results"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    session_id = Column(
        BigInteger,
        ForeignKey("crawl_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    page_id = Column(
        BigInteger,
        ForeignKey("pages.id", ondelete="CASCADE"),
        nullable=False,
    )
    pagerank_score = Column(Float(precision=53), nullable=False, default=0.0)
    ranking_position = Column(Integer, nullable=True)
    damping_factor = Column(Float(precision=53), default=0.85)
    iterations = Column(Integer, nullable=True)
    calculated_at = Column(DateTime, server_default=func.current_timestamp())

    __table_args__ = (
        UniqueConstraint("session_id", "page_id", name="unique_session_page"),
        Index("fk_pagerank_page", "page_id"),
        Index("idx_pagerank_ranking", "session_id", "ranking_position"),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "session_id": self.session_id,
            "page_id": self.page_id,
            "pagerank_score": self.pagerank_score,
            "ranking_position": self.ranking_position,
            "damping_factor": self.damping_factor,
            "iterations": self.iterations,
            "calculated_at": self.calculated_at.isoformat() if self.calculated_at else None,
        }

    def __repr__(self):
        return f"<PageRankResult rank={self.ranking_position} page_id={self.page_id} score={self.pagerank_score:.6f}>"
