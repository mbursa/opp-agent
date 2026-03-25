from __future__ import annotations

import argparse
from abc import ABC, abstractmethod

from .models import Notice


class NoticeSource(ABC):
    """Defines how notices are loaded and enriched for one concrete municipality source."""

    @classmethod
    def add_cli_arguments(cls, parser: argparse.ArgumentParser) -> None:
        """Adds source-specific CLI arguments to the shared parser."""

    @classmethod
    @abstractmethod
    def from_args(cls, args: argparse.Namespace) -> "NoticeSource":
        """Builds one source instance from parsed command-line arguments."""

    @abstractmethod
    def get_source_url(self) -> str:
        """Returns the primary source URL used for loading notices."""

    @abstractmethod
    def load_notices(self, client: "NoticeBoardClient") -> list[Notice]:
        """Loads raw notice items from the underlying source."""

    @abstractmethod
    def enrich_notice(self, client: "NoticeBoardClient", notice: Notice) -> Notice:
        """Loads source-specific detail data for one notice and enriches the notice object."""

    def enrich_notices(self, client: "NoticeBoardClient", notices: list[Notice]) -> list[Notice]:
        """Enriches a full notice batch using the source-specific detail loading strategy."""

        # Apply the same per-notice enrichment logic to the entire batch.
        for notice in notices:
            self.enrich_notice(client, notice)
        return notices


def build_notice_source_class(source_type: str) -> type[NoticeSource]:
    """Returns the configured notice source class for the selected source type."""

    # Select the concrete source implementation by name so other municipalities can plug in later.
    if source_type == "praha5_rss":
        from .sources.praha5_rss_source import Praha5RssNoticeSource

        return Praha5RssNoticeSource
    raise ValueError(f"Unsupported notice source type: {source_type}")


def build_notice_source(args: argparse.Namespace) -> NoticeSource:
    """Builds the configured notice source adapter from parsed CLI arguments."""

    # Resolve the selected source type first and then let that source parse its own arguments.
    source_class = build_notice_source_class(args.source_type)
    return source_class.from_args(args)
