from datetime import datetime
from sqlalchemy import BigInteger, Column, DateTime, Enum, ForeignKey, Index, Integer, String, Text, func
from app.extensions import db


class CrawlLog(db.Model):
    __tablename__ = "crawl_logs"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    session_id = Column(
        BigInteger,
        ForeignKey("crawl_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    page_url = Column(String(2048), nullable=True)
    log_level = Column(
        Enum("INFO", "WARNING", "ERROR", name="log_level"),
        default="INFO",
    )
    message = Column(Text, nullable=False)
    created_at = Column(DateTime, server_default=func.current_timestamp())

    __table_args__ = (
        Index("idx_logs_session", "session_id"),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "session_id": self.session_id,
            "page_url": self.page_url,
            "log_level": self.log_level,
            "message": self.message,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self):
        return f"<CrawlLog [{self.log_level}] session={self.session_id} msg={self.message[:40]}>"
