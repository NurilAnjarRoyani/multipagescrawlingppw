import ipaddress
import logging
import socket
from urllib.parse import urlparse
import requests
from config import Config
from app.crawler.url_normalizer import normalize_url

logger = logging.getLogger(__name__)

# Max HTML response size allowed (5 MB)
MAX_RESPONSE_SIZE = 5 * 1024 * 1024
MAX_REDIRECTS = 5


class SSRFSecurityError(Exception):
    """Raised when an attempt is made to access a private, loopback, or internal IP address."""
    pass


def is_safe_ip(ip_str: str) -> bool:
    """
    Check if an IP address string is safe to access from a web crawler.
    Rejects private, loopback, link-local, multicast, reserved, and cloud metadata addresses.
    """
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return False

    # Block private, loopback, link-local, multicast, and non-global reserved addresses
    if (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_unspecified
        or (ip.is_reserved and not ip.is_global)
    ):
        return False

    # Explicitly block cloud metadata service (AWS/GCP/Azure)
    if str(ip) == "169.254.169.254":
        return False

    return True


def validate_url_safety(url: str) -> tuple[bool, str]:
    """
    Validate that the URL's hostname resolves exclusively to public, routable IP addresses.
    Returns (is_safe: bool, reason: str).
    """
    try:
        parsed = urlparse(url)
        hostname = parsed.hostname
        if not hostname:
            return False, "URL does not contain a valid hostname"

        # Explicit localhost check
        if hostname.lower() in ("localhost", "localhost.localdomain", "broadcasthost"):
            return False, f"Host '{hostname}' is a forbidden local address"

        # Resolve IP addresses for hostname
        addr_info = socket.getaddrinfo(hostname, None, socket.AF_UNSPEC, socket.SOCK_STREAM)
        if not addr_info:
            return False, f"Could not resolve host '{hostname}'"

        resolved_ips = {item[4][0] for item in addr_info}
        for ip_str in resolved_ips:
            if not is_safe_ip(ip_str):
                return False, f"Host '{hostname}' resolves to unsafe/private IP address: {ip_str}"

        return True, "Safe"
    except socket.gaierror as e:
        return False, f"DNS resolution failed for host: {e}"
    except Exception as e:
        return False, f"Security validation error: {e}"


class Fetcher:
    """HTTP fetcher with strict SSRF protection, size limits, and robust error handling."""

    def __init__(self, user_agent: str = None, timeout: int = None):
        self.user_agent = user_agent or Config.USER_AGENT
        self.timeout = timeout or Config.REQUEST_TIMEOUT
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": self.user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "id,en-US;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
        })

    def fetch(self, url: str) -> dict:
        """
        Fetch HTML content from a URL with safety checks and manual redirect validation.
        Returns a dict:
        {
            "success": bool,
            "status_code": int | None,
            "content_type": str | None,
            "html": str | None,
            "final_url": str,
            "error_message": str | None,
        }
        """
        current_url = url
        redirect_count = 0

        while redirect_count <= MAX_REDIRECTS:
            # 1. SSRF Safety Check for each hop
            is_safe, reason = validate_url_safety(current_url)
            if not is_safe:
                logger.warning(f"SSRF block for '{current_url}': {reason}")
                return {
                    "success": False,
                    "status_code": None,
                    "content_type": None,
                    "html": None,
                    "final_url": current_url,
                    "error_message": f"Security blocked: {reason}",
                }

            # 2. HTTP Request with stream=True to check headers first
            try:
                response = self.session.get(
                    current_url,
                    timeout=self.timeout,
                    allow_redirects=False,
                    stream=True,
                )
            except requests.exceptions.SSLError as e:
                logger.warning(f"SSL error fetching '{current_url}': {e}")
                return {
                    "success": False,
                    "status_code": None,
                    "content_type": None,
                    "html": None,
                    "final_url": current_url,
                    "error_message": f"SSL Error: {str(e)}",
                }
            except requests.exceptions.Timeout:
                logger.warning(f"Timeout fetching '{current_url}' after {self.timeout}s")
                return {
                    "success": False,
                    "status_code": None,
                    "content_type": None,
                    "html": None,
                    "final_url": current_url,
                    "error_message": f"Request Timeout ({self.timeout}s)",
                }
            except requests.exceptions.ConnectionError as e:
                logger.warning(f"Connection error fetching '{current_url}': {e}")
                return {
                    "success": False,
                    "status_code": None,
                    "content_type": None,
                    "html": None,
                    "final_url": current_url,
                    "error_message": f"Connection Error: {str(e)}",
                }
            except Exception as e:
                logger.error(f"Unexpected error fetching '{current_url}': {e}", exc_info=True)
                return {
                    "success": False,
                    "status_code": None,
                    "content_type": None,
                    "html": None,
                    "final_url": current_url,
                    "error_message": f"Request Error: {str(e)}",
                }

            status_code = response.status_code
            raw_content_type = response.headers.get("Content-Type", "")
            content_type = raw_content_type.split(";")[0].strip().lower() if raw_content_type else ""

            # 3. Handle Redirects (301, 302, 303, 307, 308)
            if status_code in (301, 302, 303, 307, 308):
                location = response.headers.get("Location")
                if not location:
                    break
                next_url = normalize_url(location, base_url=current_url)
                if not next_url:
                    return {
                        "success": False,
                        "status_code": status_code,
                        "content_type": content_type,
                        "html": None,
                        "final_url": current_url,
                        "error_message": f"Invalid redirect location: '{location}'",
                    }
                current_url = next_url
                redirect_count += 1
                continue

            # 4. Content-Type Check (Must be HTML)
            if "text/html" not in content_type and "application/xhtml+xml" not in content_type:
                return {
                    "success": False,
                    "status_code": status_code,
                    "content_type": content_type,
                    "html": None,
                    "final_url": current_url,
                    "error_message": f"Non-HTML content type: '{content_type}'",
                }

            # 5. Check Content-Length if provided
            content_length = response.headers.get("Content-Length")
            if content_length and content_length.isdigit():
                if int(content_length) > MAX_RESPONSE_SIZE:
                    return {
                        "success": False,
                        "status_code": status_code,
                        "content_type": content_type,
                        "html": None,
                        "final_url": current_url,
                        "error_message": f"Response exceeds size limit ({content_length} bytes > {MAX_RESPONSE_SIZE})",
                    }

            # 6. Read Response Content with Byte Limit
            content_bytes = bytearray()
            try:
                for chunk in response.iter_content(chunk_size=8192):
                    content_bytes.extend(chunk)
                    if len(content_bytes) > MAX_RESPONSE_SIZE:
                        return {
                            "success": False,
                            "status_code": status_code,
                            "content_type": content_type,
                            "html": None,
                            "final_url": current_url,
                            "error_message": f"Downloaded content exceeded {MAX_RESPONSE_SIZE} bytes limit",
                        }
            except Exception as e:
                return {
                    "success": False,
                    "status_code": status_code,
                    "content_type": content_type,
                    "html": None,
                    "final_url": current_url,
                    "error_message": f"Error reading response body: {str(e)}",
                }

            # 7. Decode HTML
            encoding = response.encoding or "utf-8"
            try:
                html_text = content_bytes.decode(encoding, errors="replace")
            except Exception:
                html_text = content_bytes.decode("utf-8", errors="replace")

            # Check HTTP Status for success (2xx)
            is_success = 200 <= status_code < 300

            return {
                "success": is_success,
                "status_code": status_code,
                "content_type": content_type,
                "html": html_text if is_success else None,
                "final_url": current_url,
                "error_message": None if is_success else f"HTTP Status {status_code}",
            }

        return {
            "success": False,
            "status_code": None,
            "content_type": None,
            "html": None,
            "final_url": current_url,
            "error_message": f"Exceeded maximum redirects ({MAX_REDIRECTS})",
        }
