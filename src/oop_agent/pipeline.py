from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from .models import AgentReport, Notice


@dataclass(slots=True)
class DailyNoticeAgent:
    """Orchestrates one feed-loading run and builds a summary report."""

    def run(
        self,
        notices: list[Notice],
        source_url: str,
        target_date: str,
        author_filter: str,
        category_filter: str,
        total_notices_in_feed: int,
        published_date_filtered_notices: int,
        author_filtered_notices: int,
        category_filtered_notices: int,
    ) -> AgentReport:
        """Builds a report for the notices that remained after all active filters."""

        # Return the final report with the processing timestamp in UTC.
        return AgentReport(
            processed_at=datetime.now(timezone.utc).isoformat(),
            source_url=source_url,
            target_date=target_date,
            author_filter=author_filter,
            category_filter=category_filter,
            total_notices_in_feed=total_notices_in_feed,
            published_date_filtered_notices=published_date_filtered_notices,
            author_filtered_notices=author_filtered_notices,
            category_filtered_notices=category_filtered_notices,
            ai_relevant_notices=len(notices),
            notices=notices,
        )
