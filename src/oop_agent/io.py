from __future__ import annotations

import json
import subprocess
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

from .models import AgentReport, Notice


class NoticeBoardClient:
    """Provides reusable transport, filtering, and persistence helpers for notice sources."""

    def filter_notices_by_author(self, notices: list[Notice], author: str) -> list[Notice]:
        """Keeps only notices whose author exactly matches the requested value."""

        # Normalize the comparison to handle casing differences and surrounding whitespace.
        author_normalized = author.strip().casefold()

        # The filter is intentionally strict because the author defines the domain scope.
        return [notice for notice in notices if notice.author.strip().casefold() == author_normalized]

    def filter_notices_by_published_date(self, notices: list[Notice], target_date: str) -> list[Notice]:
        """Keeps only notices whose publication date matches the requested calendar date."""

        # Compare only the calendar date portion of the parsed RSS publication timestamp.
        return [notice for notice in notices if self._extract_notice_date(notice) == target_date]

    def filter_notices_by_category(self, notices: list[Notice], category: str) -> list[Notice]:
        """Keeps only notices whose detail-page category exactly matches the requested value."""

        # Normalize both sides of the comparison to keep matching stable.
        category_normalized = category.strip().casefold()

        # The category filter is applied after detail enrichment because RSS does not contain it.
        return [notice for notice in notices if notice.category.strip().casefold() == category_normalized]

    def write_report(self, path: Path, report: AgentReport) -> None:
        """Writes the final report to a JSON file and creates the target directory if needed."""

        # Ensure the output directory exists even on the first run.
        path.parent.mkdir(parents=True, exist_ok=True)

        # Serialize the report in a readable form while preserving Czech characters.
        path.write_text(
            json.dumps(report.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def fetch_url(self, url: str) -> bytes:
        """Downloads a URL, preferring urllib and falling back to `curl` when needed."""

        try:
            # The primary path uses Python's standard library.
            with urlopen(url) as response:
                return response.read()
        except URLError:
            # In some sandboxes urllib can fail on DNS resolution, so keep a fallback path.
            completed = subprocess.run(
                ["curl", "-fsSL", url],
                check=True,
                capture_output=True,
            )
            return completed.stdout

    def _extract_notice_date(self, notice: Notice) -> str | None:
        """Extracts the calendar date from the notice publication timestamp."""

        # Skip values that were not parsed into the expected ISO timestamp shape.
        if not notice.published_at:
            return None
        try:
            return notice.published_at[:10]
        except ValueError:
            return None
