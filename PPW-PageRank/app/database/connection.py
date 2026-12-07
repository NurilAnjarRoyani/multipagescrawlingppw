import logging
from sqlalchemy import text
from app.extensions import db

logger = logging.getLogger(__name__)


def check_database_connection():
    """
    Test database connection by executing a lightweight SELECT 1 query.
    Returns (success: bool, message: str).
    """
    try:
        with db.engine.connect() as conn:
            result = conn.execute(text("SELECT 1")).scalar()
            if result == 1:
                return True, "Database connection successful."
            return False, f"Unexpected response from database: {result}"
    except Exception as e:
        logger.error(f"Database connection error: {str(e)}", exc_info=True)
        return False, str(e)


def verify_tables():
    """
    Verify that all 5 required tables exist and are readable.
    Returns a dict with table names and their row counts or error.
    """
    required_tables = [
        "crawl_sessions",
        "pages",
        "links",
        "pagerank_results",
        "crawl_logs",
    ]
    status = {}

    try:
        with db.engine.connect() as conn:
            for table in required_tables:
                try:
                    count = conn.execute(text(f"SELECT COUNT(*) FROM `{table}`")).scalar()
                    status[table] = {"accessible": True, "row_count": count}
                except Exception as ex:
                    status[table] = {"accessible": False, "error": str(ex)}
    except Exception as e:
        logger.error(f"Error checking tables: {str(e)}", exc_info=True)
        return False, {"error": str(e)}

    all_accessible = all(info.get("accessible", False) for info in status.values())
    return all_accessible, status
