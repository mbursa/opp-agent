"""Central configuration values for the municipal notice board agent."""

import os

# IANA timezone used when the agent derives the current local date.
LOCAL_TIMEZONE_NAME = os.environ.get("LOCAL_TIMEZONE_NAME", "Europe/Prague")

# Source adapter used to load notice items for the current municipality.
DEFAULT_NOTICE_SOURCE_TYPE = os.environ.get("DEFAULT_NOTICE_SOURCE_TYPE", "praha5_rss")

# RSS feed URL for the Prague 5 municipal notice board source.
PRAHA5_NOTICEBOARD_RSS_URL = os.environ.get("PRAHA5_NOTICEBOARD_RSS_URL", "https://eud.praha5.cz/pub/rss/13000002/MC05AWO0A02N/")

# Default department name used for author-based notice filtering.
DEFAULT_TARGET_AUTHOR = os.environ.get("DEFAULT_TARGET_AUTHOR", "Odbor dopravy")

# Default notice category used for filtering detail pages after RSS ingestion.
DEFAULT_TARGET_CATEGORY = os.environ.get("DEFAULT_TARGET_CATEGORY", "Opatření obecné povahy")

# Base URL for the OpenAI Responses API used for PDF-based notice analysis.
OPENAI_RESPONSES_API_URL = os.environ.get("OPENAI_RESPONSES_API_URL", "https://api.openai.com/v1/responses")

# Default model used for structured PDF analysis through the OpenAI API.
DEFAULT_OPENAI_MODEL = os.environ.get("DEFAULT_OPENAI_MODEL", "gpt-4.1")

# Default reasoning effort used with the selected OpenAI model.
DEFAULT_OPENAI_REASONING_EFFORT = os.environ.get("DEFAULT_OPENAI_REASONING_EFFORT", "medium")

# System-level instruction sent to the OpenAI model for notice analysis.
OPENAI_NOTICE_ANALYSIS_INSTRUCTIONS = os.environ.get(
    "OPENAI_NOTICE_ANALYSIS_INSTRUCTIONS",
    (
        "You are a precise legal-document analyst. "
        "Use only the supplied notice metadata and PDF attachments. "
        "If the documents do not provide enough evidence, be conservative and set "
        "is_relevant_measure to false. Return only the requested JSON structure. "
        "Write summary in Czech."
    ),
).replace("\\n", "\n")

# User-level prompt template sent to the OpenAI model for one notice.
OPENAI_NOTICE_ANALYSIS_TEXT_TEMPLATE = os.environ.get(
    "OPENAI_NOTICE_ANALYSIS_TEXT_TEMPLATE",
    """
Analyze this municipal notice and decide whether it is a relevant measure.
Notice title: {title}
Decide:
1. Whether this is a measure issued for the purpose of proposing a permanent change to local traffic signage.
2. Whether the measure is intended only for disabled persons.
3. Whether the measure is relevant, meaning the answer to 1 is yes and the answer to 2 is no.
Return JSON that matches the provided schema exactly.
""",
).replace("\\n", "\n")

# OpenAI API key loaded from the standard environment variable.
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")

# Maximum number of characters sent to the model from one attachment text extraction.
OPENAI_MAX_ATTACHMENT_CHARS = int(os.environ.get("OPENAI_MAX_ATTACHMENT_CHARS", "12000"))

# Maximum total number of characters sent to the model across all attachments for one notice.
OPENAI_MAX_TOTAL_ATTACHMENT_CHARS = int(os.environ.get("OPENAI_MAX_TOTAL_ATTACHMENT_CHARS", "30000"))

# Recipient address for notice alert emails.
EMAIL_RECIPIENT = os.environ.get("NOTICE_EMAIL_RECIPIENT")

# Sender address used for outgoing notice alert emails.
EMAIL_SENDER = os.environ.get("NOTICE_EMAIL_SENDER")

# SMTP server host used for outgoing notice alert emails.
SMTP_HOST = os.environ.get("NOTICE_SMTP_HOST")

# SMTP server port used for outgoing notice alert emails.
SMTP_PORT = int(os.environ.get("NOTICE_SMTP_PORT", "587"))

# Optional SMTP username used for authentication.
SMTP_USERNAME = os.environ.get("NOTICE_SMTP_USERNAME")

# Optional SMTP password used for authentication.
SMTP_PASSWORD = os.environ.get("NOTICE_SMTP_PASSWORD")

# Controls whether the SMTP connection should be upgraded with STARTTLS.
SMTP_USE_STARTTLS = os.environ.get("NOTICE_SMTP_USE_STARTTLS", "true").lower() == "true"
