import logging
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser
import requests
from config import Config
from app.crawler.fetcher import validate_url_safety

logger = logging.getLogger(__name__)


class RobotsChecker:
    """Manages and caches robots.txt rules per domain."""

    def __init__(self, user_agent: str = None, timeout: int = None):
        self.user_agent = user_agent or Config.USER_AGENT
        self.timeout = timeout or 5
        self._parsers: dict[str, RobotFileParser | None] = {}

    def is_allowed(self, url: str) -> bool:
        """
        Check if URL is allowed to be crawled according to robots.txt.
        Returns True if allowed or if robots.txt is not present/accessible.
        """
        try:
            parsed = urlparse(url)
            origin = f"{parsed.scheme}://{parsed.netloc}"
        except Exception:
            return True

        if origin in self._parsers:
            parser = self._parsers[origin]
            if parser is None:
                return True
            try:
                return parser.can_fetch(self.user_agent, url)
            except Exception:
                return True

        # First validate SSRF for the robots.txt origin
        robots_url = f"{origin}/robots.txt"
        is_safe, _ = validate_url_safety(robots_url)
        if not is_safe:
            # Cannot safely access origin
            self._parsers[origin] = None
            return False

        # Fetch robots.txt with timeout
        parser = RobotFileParser()
        parser.set_url(robots_url)
        try:
            resp = requests.get(
                robots_url,
                headers={"User-Agent": self.user_agent},
                timeout=self.timeout,
                allow_redirects=True,
            )
            if resp.status_code == 200:
                parser.parse(resp.text.splitlines())
                self._parsers[origin] = parser
                allowed = parser.can_fetch(self.user_agent, url)
                logger.info(f"Robots.txt parsed for {origin}: url={url} allowed={allowed}")
                return allowed
            elif resp.status_code in (401, 403):
                # Explicitly forbidden site root
                self._parsers[origin] = parser
                parser.parse(["User-agent: *", "Disallow: /"])
                return False
            else:
                # 404 or other status -> allow crawling
                self._parsers[origin] = None
                return True
        except Exception as e:
            logger.debug(f"Could not read robots.txt for {origin} ({e}), default allowing access.")
            self._parsers[origin] = None
            return True
