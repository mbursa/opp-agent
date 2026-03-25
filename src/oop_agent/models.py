from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass(slots=True)
class Attachment:
    """Represents a single attachment linked to a notice board entry."""

    name: str
    url: str


@dataclass(slots=True)
class Notice:
    """Stores the core metadata for one item loaded from the RSS feed."""

    id: str
    title: str
    author: str = ""
    summary: str = ""
    published_at: str = ""
    detail_url: str = ""
    category: str = ""
    attachments: list[Attachment] = field(default_factory=list)
    ai_analysis: "NoticeAIAnalysis | None" = None

    def to_dict(self) -> dict:
        """Converts the notice into a dictionary suitable for JSON serialization."""

        # Convert the dataclass into a plain dictionary structure.
        return asdict(self)


@dataclass(slots=True)
class NoticeAIAnalysis:
    """Stores the OpenAI-based assessment of one filtered notice."""

    is_permanent_local_signage_change_proposal: bool
    is_for_disabled_only: bool
    is_relevant_measure: bool
    summary: str
    evidence: list[str]


@dataclass(slots=True)
class AgentReport:
    """Represents the aggregated output of a single feed loading run."""

    processed_at: str
    source_url: str
    target_date: str
    author_filter: str
    category_filter: str
    total_notices_in_feed: int
    published_date_filtered_notices: int
    author_filtered_notices: int
    category_filtered_notices: int
    ai_relevant_notices: int
    notices: list[Notice]

    def to_dict(self) -> dict:
        """Converts the full report into a dictionary for output or persistence."""

        # Serialize the top-level structure manually to keep nested records consistent.
        return {
            "processed_at": self.processed_at,
            "source_url": self.source_url,
            "target_date": self.target_date,
            "author_filter": self.author_filter,
            "category_filter": self.category_filter,
            "total_notices_in_feed": self.total_notices_in_feed,
            "published_date_filtered_notices": self.published_date_filtered_notices,
            "author_filtered_notices": self.author_filtered_notices,
            "category_filtered_notices": self.category_filtered_notices,
            "ai_relevant_notices": self.ai_relevant_notices,
            "notices": [item.to_dict() for item in self.notices],
        }
