import hashlib
import re
from urllib.parse import (
    parse_qsl,
    unquote,
    urlencode,
    urljoin,
    urlparse,
    urlunparse,
)

# File extensions to ignore during crawling (non-HTML binary/media assets)
IGNORED_EXTENSIONS = {
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".zip", ".rar", ".7z", ".tar", ".gz", ".bz2",
    ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".svg", ".webp", ".ico",
    ".mp3", ".wav", ".ogg", ".mp4", ".avi", ".mkv", ".mov", ".wmv",
    ".css", ".js", ".json", ".xml", ".rss", ".atom",
    ".exe", ".dmg", ".apk", ".iso", ".bin",
}


def compute_url_hash(url: str) -> str:
    """Compute standard SHA-256 hex digest for a normalized URL string."""
    if not url:
        return ""
    return hashlib.sha256(url.encode("utf-8")).hexdigest()


def normalize_url(raw_url: str, base_url: str = None) -> str | None:
    """
    Normalize a raw URL against an optional base URL.
    Returns the normalized URL string if valid, or None if rejected.
    """
    if not raw_url or not isinstance(raw_url, str):
        return None

    raw_url = raw_url.strip()
    if not raw_url:
        return None

    # Filter out javascript, mailto, tel, data, and call schemes immediately
    lower_raw = raw_url.lower()
    if lower_raw.startswith(("javascript:", "mailto:", "tel:", "data:", "sms:", "#")):
        return None

    # Resolve relative URL against base_url
    if base_url:
        try:
            raw_url = urljoin(base_url, raw_url)
        except Exception:
            return None

    try:
        parsed = urlparse(raw_url)
    except Exception:
        return None

    # Scheme must strictly be http or https
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https"):
        return None

    # Netloc (hostname and optional port)
    netloc = parsed.netloc.lower().strip()
    if not netloc:
        return None

    # Normalize default ports
    if ":" in netloc:
        host, port_str = netloc.split(":", 1)
        if (scheme == "http" and port_str == "80") or (scheme == "https" and port_str == "443"):
            netloc = host
    else:
        host = netloc

    # Hostname validation (cannot be empty)
    if not host or host.startswith(".") or host.endswith("."):
        return None

    # Path normalization
    path = parsed.path or "/"
    # Collapse multiple consecutive slashes except at the beginning
    path = re.sub(r"/{2,}", "/", path)

    # Decode percent-encoded alphanumeric characters to prevent duplicate variations
    try:
        path = unquote(path)
    except Exception:
        pass

    # Check ignored file extensions in path
    path_lower = path.lower()
    # Check if path ends with any binary extension (ignoring query strings)
    for ext in IGNORED_EXTENSIONS:
        if path_lower.endswith(ext):
            return None

    # Trailing slash consistency:
    # If path is empty, make it '/'
    if not path:
        path = "/"
    elif len(path) > 1 and path.endswith("/"):
        # Strip trailing slash for non-root paths unless it's a known directory
        # Standardize: remove trailing slash so /about and /about/ are identical
        path = path.rstrip("/")

    # Query string normalization: parse, sort parameters, and reconstruct
    query = ""
    if parsed.query:
        try:
            params = parse_qsl(parsed.query, keep_blank_values=True)
            # Sort params for consistency
            params.sort()
            query = urlencode(params)
        except Exception:
            query = parsed.query

    # Discard fragment (#section) per specification
    fragment = ""

    # Reconstruct normalized URL
    normalized = urlunparse((scheme, netloc, path, "", query, fragment))
    return normalized


def get_domain(url: str) -> str:
    """Extract clean domain/hostname from a URL."""
    try:
        parsed = urlparse(url)
        domain = parsed.hostname or parsed.netloc
        return domain.lower() if domain else ""
    except Exception:
        return ""


def is_valid_http_url(url: str) -> bool:
    """Check if URL is valid HTTP/HTTPS."""
    norm = normalize_url(url)
    return norm is not None
