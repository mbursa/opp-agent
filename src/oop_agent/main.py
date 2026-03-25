from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from .config import (
    DEFAULT_NOTICE_SOURCE_TYPE,
    DEFAULT_OPENAI_MODEL,
    DEFAULT_OPENAI_REASONING_EFFORT,
    DEFAULT_TARGET_AUTHOR,
    DEFAULT_TARGET_CATEGORY,
    EMAIL_RECIPIENT,
    EMAIL_SENDER,
    LOCAL_TIMEZONE_NAME,
    OPENAI_API_KEY,
    OPENAI_MAX_ATTACHMENT_CHARS,
    OPENAI_MAX_TOTAL_ATTACHMENT_CHARS,
    OPENAI_NOTICE_ANALYSIS_INSTRUCTIONS,
    OPENAI_NOTICE_ANALYSIS_TEXT_TEMPLATE,
    OPENAI_RESPONSES_API_URL,
    SMTP_HOST,
    SMTP_PASSWORD,
    SMTP_PORT,
    SMTP_USERNAME,
    SMTP_USE_STARTTLS,
)
from .io import NoticeBoardClient
from .notifier import NoticeEmailNotifier
from .openai_client import OpenAINoticeAnalyzer
from .pipeline import DailyNoticeAgent
from .source_registry import build_notice_source, build_notice_source_class


def _parse_bool_flag(raw_value: str) -> bool:
    """Parses a human-friendly boolean CLI value."""

    # Normalize common textual boolean values used in shell commands and env files.
    normalized = raw_value.strip().lower()
    if normalized in {"1", "true", "yes", "y", "on"}:
        return True
    if normalized in {"0", "false", "no", "n", "off"}:
        return False
    raise argparse.ArgumentTypeError("Expected a boolean value such as true/false.")


def _decode_cli_multiline(raw_value: str) -> str:
    """Converts escaped newline sequences from the CLI into actual line breaks."""

    # Keep CLI behavior aligned with .env parsing for prompt-related options.
    return raw_value.replace("\\n", "\n")


def build_parser(add_help: bool = True) -> argparse.ArgumentParser:
    """Builds the generic CLI interface shared by all notice source adapters."""

    # Define the program description and all supported command-line arguments.
    parser = argparse.ArgumentParser(
        add_help=add_help,
        description=(
            "Zakladni agent pro vyber opatreni obecne povahy "
            "z RSS feedu uredni desky."
        )
    )
    parser.add_argument(
        "--source-type",
        default=DEFAULT_NOTICE_SOURCE_TYPE,
        help="Typ source adapteru, například praha5_rss.",
    )
    parser.add_argument(
        "--author",
        default=DEFAULT_TARGET_AUTHOR,
        help="Vybere jen polozky se shodnym polem author.",
    )
    parser.add_argument(
        "--category",
        default=DEFAULT_TARGET_CATEGORY,
        help="Vybere jen polozky se shodnou kategorii z detailu oznameni.",
    )
    parser.add_argument(
        "--date",
        help="Vybere jen polozky z tohoto data ve formatu YYYY-MM-DD. Vychozi je predchozi den.",
    )
    parser.add_argument(
        "--local-timezone-name",
        default=LOCAL_TIMEZONE_NAME,
        help="IANA timezone pouzita pro odvozeni vychoziho data.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Volitelna cesta, kam se ma ulozit JSON report.",
    )
    parser.add_argument(
        "--openai-api-key",
        default=OPENAI_API_KEY,
        help="API klic pro OpenAI Responses API.",
    )
    parser.add_argument(
        "--openai-responses-api-url",
        default=OPENAI_RESPONSES_API_URL,
        help="URL endpointu OpenAI Responses API.",
    )
    parser.add_argument(
        "--openai-model",
        default=DEFAULT_OPENAI_MODEL,
        help="Model pouzity pro AI analyzu oznámení.",
    )
    parser.add_argument(
        "--openai-reasoning-effort",
        default=DEFAULT_OPENAI_REASONING_EFFORT,
        help="Reasoning effort pro modely, ktere ho podporuji.",
    )
    parser.add_argument(
        "--openai-notice-analysis-instructions",
        default=OPENAI_NOTICE_ANALYSIS_INSTRUCTIONS,
        type=_decode_cli_multiline,
        help="System instructions pro AI analyzu oznámení.",
    )
    parser.add_argument(
        "--openai-notice-analysis-text-template",
        default=OPENAI_NOTICE_ANALYSIS_TEXT_TEMPLATE,
        type=_decode_cli_multiline,
        help="User prompt template pro AI analyzu oznámení.",
    )
    parser.add_argument(
        "--openai-max-attachment-chars",
        type=int,
        default=OPENAI_MAX_ATTACHMENT_CHARS,
        help="Maximalni pocet znaku z jedne prilohy odeslanych do AI.",
    )
    parser.add_argument(
        "--openai-max-total-attachment-chars",
        type=int,
        default=OPENAI_MAX_TOTAL_ATTACHMENT_CHARS,
        help="Maximalni celkovy pocet znaku ze vsech priloh pro jedno oznámení.",
    )
    parser.add_argument(
        "--notice-email-recipient",
        default=EMAIL_RECIPIENT,
        help="Prijemce emailoveho upozorneni.",
    )
    parser.add_argument(
        "--notice-email-sender",
        default=EMAIL_SENDER,
        help="Odesilatel emailoveho upozorneni.",
    )
    parser.add_argument(
        "--notice-smtp-host",
        default=SMTP_HOST,
        help="SMTP host pro odeslani emailu.",
    )
    parser.add_argument(
        "--notice-smtp-port",
        type=int,
        default=SMTP_PORT,
        help="SMTP port pro odeslani emailu.",
    )
    parser.add_argument(
        "--notice-smtp-username",
        default=SMTP_USERNAME,
        help="SMTP username pro autentizaci.",
    )
    parser.add_argument(
        "--notice-smtp-password",
        default=SMTP_PASSWORD,
        help="SMTP heslo pro autentizaci.",
    )
    parser.add_argument(
        "--notice-smtp-use-starttls",
        type=_parse_bool_flag,
        default=SMTP_USE_STARTTLS,
        help="Zda se ma po pripojeni k SMTP pouzit STARTTLS.",
    )
    return parser


def _parse_args() -> argparse.Namespace:
    """Builds the parser in two phases so each source can contribute its own CLI options."""

    # Parse the generic options first so the selected source type is known.
    preliminary_parser = build_parser(add_help=False)
    preliminary_args, _ = preliminary_parser.parse_known_args()

    # Let the selected source extend the parser with its own configuration arguments.
    parser = build_parser()
    source_class = build_notice_source_class(preliminary_args.source_type)
    source_class.add_cli_arguments(parser)

    # Parse again once the full source-specific CLI surface is available.
    return parser.parse_args()


def _resolve_target_date(raw_date: str | None, local_timezone_name: str) -> str:
    """Resolves the requested date or falls back to the previous local date in Prague."""

    # Use the explicit CLI date when provided so historical re-runs are deterministic.
    if raw_date:
        try:
            return datetime.strptime(raw_date, "%Y-%m-%d").date().isoformat()
        except ValueError as error:
            raise ValueError("--date must use the YYYY-MM-DD format.") from error

    # Otherwise default to the previous date in the configured local timezone.
    return (datetime.now(ZoneInfo(local_timezone_name)).date() - timedelta(days=1)).isoformat()


def main() -> int:
    """Runs the full agent flow from RSS loading to printing or saving the result."""

    # Read the run configuration from command-line arguments.
    args = _parse_args()
    target_date = _resolve_target_date(args.date, args.local_timezone_name)

    # Create the client that handles RSS access and report persistence.
    client = NoticeBoardClient()
    analyzer = OpenAINoticeAnalyzer(
        api_key=args.openai_api_key,
        model=args.openai_model,
        reasoning_effort=args.openai_reasoning_effort,
        responses_api_url=args.openai_responses_api_url,
        notice_analysis_instructions=args.openai_notice_analysis_instructions,
        notice_analysis_text_template=args.openai_notice_analysis_text_template,
        max_attachment_chars=args.openai_max_attachment_chars,
        max_total_attachment_chars=args.openai_max_total_attachment_chars,
    )
    notifier = NoticeEmailNotifier(
        recipient=args.notice_email_recipient,
        sender=args.notice_email_sender,
        smtp_host=args.notice_smtp_host,
        smtp_port=args.notice_smtp_port,
        smtp_username=args.notice_smtp_username,
        smtp_password=args.notice_smtp_password,
        smtp_use_starttls=args.notice_smtp_use_starttls,
    )
    source = build_notice_source(args)

    # Fail fast when the OpenAI configuration is incomplete.
    analyzer.ensure_configured()

    # Load notices from the configured source adapter and restrict them to the target department.
    all_notices = source.load_notices(client)
    date_filtered_notices = client.filter_notices_by_published_date(all_notices, target_date)
    author_filtered_notices = client.filter_notices_by_author(date_filtered_notices, args.author)

    # Load source-specific detail information and then keep only the target category.
    enriched_notices = source.enrich_notices(client, author_filtered_notices)
    category_filtered_notices = client.filter_notices_by_category(enriched_notices, args.category)

    # Send the remaining notices to the OpenAI API and keep only the relevant measures.
    analyzed_notices = analyzer.analyze_notices(category_filtered_notices)
    notices = [notice for notice in analyzed_notices if notice.ai_analysis and notice.ai_analysis.is_relevant_measure]

    # Build a report for the filtered notice batch.
    agent = DailyNoticeAgent()
    report = agent.run(
        notices=notices,
        source_url=source.get_source_url(),
        target_date=target_date,
        author_filter=args.author,
        category_filter=args.category,
        total_notices_in_feed=len(all_notices),
        published_date_filtered_notices=len(date_filtered_notices),
        author_filtered_notices=len(author_filtered_notices),
        category_filtered_notices=len(category_filtered_notices),
    )

    # Always print the result to standard output as readable JSON.
    serialized = json.dumps(report.to_dict(), ensure_ascii=False, indent=2)
    print(serialized)

    # Send an email alert when the run found at least one relevant notice.
    if report.ai_relevant_notices > 0:
        notifier.send_report(report)

    # If an output path was provided, persist the same report to disk as well.
    if args.output:
        client.write_report(args.output, report)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
