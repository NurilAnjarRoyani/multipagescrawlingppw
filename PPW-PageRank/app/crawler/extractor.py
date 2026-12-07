import logging
import re
from bs4 import BeautifulSoup
from app.crawler.url_normalizer import (
    compute_url_hash,
    get_domain,
    normalize_url,
)

logger = logging.getLogger(__name__)


class Extractor:
    """HTML parser and hyperlink extractor using BeautifulSoup."""

    @staticmethod
    def extract(html: str, base_url: str) -> dict:
        """
        Extract page title and outgoing hyperlinks from HTML content.
        Returns:
        {
            "title": str,
            "links": list[dict] where each dict contains:
                {
                    "target_url": str,
                    "target_url_hash": str,
                    "domain": str,
                    "anchor_text": str,
                }
        }
        """
        if not html or not isinstance(html, str):
            return {"title": "", "links": []}

        try:
            soup = BeautifulSoup(html, "html.parser")
        except Exception as e:
            logger.warning(f"Error parsing HTML with BeautifulSoup: {e}")
            return {"title": "", "links": []}

        # 1. Extract Page Title
        title = ""
        title_tag = soup.find("title")
        if title_tag and title_tag.string:
            title = re.sub(r"\s+", " ", title_tag.string).strip()

        # 2. Extract Hyperlinks
        discovered_links = []
        seen_targets = set()  # Deduplicate links per page

        for a_tag in soup.find_all("a", href=True):
            raw_href = a_tag["href"]
            if not raw_href or not isinstance(raw_href, str):
                continue

            raw_href = raw_href.strip()
            # Fast filter out obvious non-web links
            if raw_href.startswith(("#", "javascript:", "mailto:", "tel:", "data:", "sms:")):
                continue

            # Normalize link against source page URL
            target_url = normalize_url(raw_href, base_url=base_url)
            if not target_url:
                continue

            target_hash = compute_url_hash(target_url)

            # Avoid adding multiple duplicate links from the same source page to the same target URL
            if target_hash in seen_targets:
                continue

            seen_targets.add(target_hash)

            # Extract anchor text: either textual content or alt attribute of child img
            anchor_text = a_tag.get_text(separator=" ", strip=True)
            if not anchor_text:
                img_child = a_tag.find("img")
                if img_child and img_child.get("alt"):
                    anchor_text = img_child["alt"].strip()

            # Clean and truncate anchor text to prevent excessive database string size
            if anchor_text:
                anchor_text = re.sub(r"\s+", " ", anchor_text).strip()[:500]
            else:
                anchor_text = ""

            domain = get_domain(target_url)

            discovered_links.append({
                "target_url": target_url,
                "target_url_hash": target_hash,
                "domain": domain,
                "anchor_text": anchor_text,
            })

        return {
            "title": title,
            "links": discovered_links,
        }
