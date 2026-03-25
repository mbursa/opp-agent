from __future__ import annotations

import argparse
import re
from email.utils import parsedate_to_datetime
from html import unescape
from urllib.parse import quote, urljoin, urlsplit, urlunsplit
from xml.etree import ElementTree

from ..config import PRAHA5_NOTICEBOARD_RSS_URL
from ..models import Attachment, Notice
from ..source_registry import NoticeSource


class Praha5RssNoticeSource(NoticeSource):
    """Loads Prague 5 municipal notices from the current RSS-based publication source."""

    @classmethod
    def add_cli_arguments(cls, parser: argparse.ArgumentParser) -> None:
        """Adds Prague 5-specific CLI arguments to the shared parser."""

        # Expose the RSS URL as a source-specific option instead of hardcoding it in main.py.
        parser.add_argument(
            "--praha5-rss-url",
            default=PRAHA5_NOTICEBOARD_RSS_URL,
            help="URL RSS zdroje oznámení pro source adapter Praha 5.",
        )

    @classmethod
    def from_args(cls, args: argparse.Namespace) -> "Praha5RssNoticeSource":
        """Builds the Prague 5 source instance from parsed command-line arguments."""

        # Bind the source to the Prague 5 RSS URL selected from CLI or environment.
        return cls(rss_url=args.praha5_rss_url)

    def __init__(self, rss_url: str) -> None:
        """Stores the RSS URL used by the Prague 5 source adapter."""

        # Keep the RSS URL on the source instance so the loader remains source-specific.
        self.rss_url = rss_url

    def get_source_url(self) -> str:
        """Returns the Prague 5 RSS URL used for the current run."""

        # Report the exact configured RSS URL for traceability in logs and JSON output.
        return self.rss_url

    def load_notices(self, client: "NoticeBoardClient") -> list[Notice]:
        """Downloads the Prague 5 RSS feed and converts each `item` into a Notice model."""

        # Fetch the raw XML payload from the source RSS URL.
        xml_bytes = client.fetch_url(self.rss_url)

        # Parse the XML tree and validate the presence of the standard `channel` node.
        root = ElementTree.fromstring(xml_bytes)
        channel = root.find("channel")
        if channel is None:
            raise ValueError("RSS feed neobsahuje element channel.")

        # Extract only the fields the current agent needs from each RSS item.
        notices: list[Notice] = []
        for item in channel.findall("item"):
            notices.append(
                Notice(
                    id=(item.findtext("guid") or item.findtext("link") or "").strip(),
                    title=(item.findtext("title") or "").strip(),
                    author=(item.findtext("author") or "").strip(),
                    summary=(item.findtext("description") or "").strip(),
                    published_at=self._parse_pub_date(item.findtext("pubDate")),
                    detail_url=self._normalize_detail_url((item.findtext("link") or "").strip()),
                )
            )

        # Return a list of notices ready for downstream filtering.
        return notices

    def enrich_notice(self, client: "NoticeBoardClient", notice: Notice) -> Notice:
        """Loads the Prague 5 detail page and fills in category and attachment links."""

        # Fetch the notice detail page using the normalized HTTPS URL.
        normalized_url = self._normalize_detail_url(notice.detail_url)
        html_text = client.fetch_url(normalized_url).decode("utf-8", errors="replace")

        # Extract the Prague 5-specific metadata fields and attachment list from the detail page.
        notice.category = self._extract_detail_field(html_text, "Kategorie")
        notice.attachments = self._extract_pdf_attachments(html_text, normalized_url)
        return notice

    def _parse_pub_date(self, value: str | None) -> str:
        """Converts an RSS `pubDate` value to ISO format and falls back to the original text."""

        # Avoid unnecessary parsing work for empty or missing date values.
        if not value:
            return ""
        try:
            # Return a consistent ISO representation when parsing succeeds.
            return parsedate_to_datetime(value).isoformat()
        except (TypeError, ValueError, IndexError, OverflowError):
            # Preserve the original value when parsing fails for traceability.
            return value

    def _normalize_detail_url(self, url: str) -> str:
        """Rewrites detail URLs to HTTPS when the source still publishes HTTP links."""

        # Replace only the leading scheme and leave the rest of the URL untouched.
        if url.startswith("http://"):
            return "https://" + url[len("http://") :]
        return url

    def _extract_detail_field(self, html_text: str, field_name: str) -> str:
        """Extracts a label-value pair from the Prague 5 notice detail table."""

        # Match one table row where the requested field name appears in a `<th>` cell.
        pattern = (
            rf"<th>\s*{re.escape(field_name)}\s*</th>\s*"
            rf"<td>(.*?)</td>"
        )
        match = re.search(pattern, html_text, flags=re.IGNORECASE | re.DOTALL)
        if match is None:
            return ""

        # Remove any nested HTML tags and decode HTML entities before returning the value.
        field_value = re.sub(r"<[^>]+>", "", match.group(1))
        return unescape(field_value).strip()

    def _extract_pdf_attachments(self, html_text: str, page_url: str) -> list[Attachment]:
        """Extracts linked PDF attachments from the Prague 5 notice detail page."""

        # Find all anchor tags pointing to PDF files in the notice detail content.
        matches = re.findall(
            r'<a\s+href="([^"]+\.pdf)"[^>]*>(.*?)</a>',
            html_text,
            flags=re.IGNORECASE | re.DOTALL,
        )
        attachments: list[Attachment] = []
        for href, label in matches:
            # Normalize both the file URL and the visible file name stored in the model.
            attachment_url = self._resolve_relative_url(page_url, unescape(href).strip())
            attachment_name = re.sub(r"<[^>]+>", "", label)
            attachment_name = unescape(attachment_name).strip()
            attachments.append(
                Attachment(
                    name=attachment_name,
                    url=attachment_url,
                )
            )

        # Keep the extracted PDFs in the same order as they appear on the detail page.
        return attachments

    def _resolve_relative_url(self, page_url: str, raw_url: str) -> str:
        """Resolves relative attachment URLs against the current detail page URL."""

        # Resolve relative paths against the detail page and normalize the final URL.
        normalized_url = self._normalize_detail_url(raw_url)
        resolved_url = urljoin(page_url, normalized_url)
        return self._encode_url(resolved_url)

    def _encode_url(self, url: str) -> str:
        """Percent-encodes unsafe URL characters while preserving the URL structure."""

        # Split the URL into components so only the path and query parts are encoded.
        split_url = urlsplit(url)
        encoded_path = quote(split_url.path, safe="/%")
        encoded_query = quote(split_url.query, safe="=&%")
        return urlunsplit(
            (
                split_url.scheme,
                split_url.netloc,
                encoded_path,
                encoded_query,
                split_url.fragment,
            )
        )
