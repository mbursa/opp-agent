from __future__ import annotations

import json
import subprocess
import tempfile
from dataclasses import dataclass
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from .config import (
    DEFAULT_OPENAI_MODEL,
    DEFAULT_OPENAI_REASONING_EFFORT,
    OPENAI_API_KEY,
    OPENAI_MAX_ATTACHMENT_CHARS,
    OPENAI_NOTICE_ANALYSIS_INSTRUCTIONS,
    OPENAI_NOTICE_ANALYSIS_TEXT_TEMPLATE,
    OPENAI_MAX_TOTAL_ATTACHMENT_CHARS,
    OPENAI_RESPONSES_API_URL,
)
from .models import Notice, NoticeAIAnalysis


@dataclass(slots=True)
class OpenAINoticeAnalyzer:
    """Uses the OpenAI Responses API to assess whether a notice is relevant."""

    api_key: str | None = None
    model: str = DEFAULT_OPENAI_MODEL
    reasoning_effort: str = DEFAULT_OPENAI_REASONING_EFFORT
    responses_api_url: str = OPENAI_RESPONSES_API_URL
    notice_analysis_instructions: str = OPENAI_NOTICE_ANALYSIS_INSTRUCTIONS
    notice_analysis_text_template: str = OPENAI_NOTICE_ANALYSIS_TEXT_TEMPLATE
    max_attachment_chars: int = OPENAI_MAX_ATTACHMENT_CHARS
    max_total_attachment_chars: int = OPENAI_MAX_TOTAL_ATTACHMENT_CHARS

    def __post_init__(self) -> None:
        """Loads the API key from the environment when it is not passed explicitly."""

        # Prefer an explicit API key, but fall back to the central configuration value.
        if self.api_key is None:
            self.api_key = OPENAI_API_KEY

    def ensure_configured(self) -> None:
        """Validates that the analyzer has the minimum configuration needed to run."""

        # The OpenAI API cannot be called without an API key.
        if not self.api_key:
            raise ValueError(
                "OPENAI_API_KEY is not set. Set it in the environment before running the agent."
            )

    def analyze_notices(self, notices: list[Notice]) -> list[Notice]:
        """Runs AI analysis for each notice and stores the result on the notice object."""

        # Analyze notices one by one so each request stays tightly scoped to one measure.
        for notice in notices:
            notice.ai_analysis = self.analyze_notice(notice)

        # Return the same notice instances after in-place enrichment for convenient chaining.
        return notices

    def analyze_notice(self, notice: Notice) -> NoticeAIAnalysis:
        """Analyzes a single notice using its PDF attachments as model input."""

        # The analyzer cannot run without an API key because requests must be authenticated.
        self.ensure_configured()

        # If there are no PDF attachments, return a conservative non-relevant result.
        if not notice.attachments:
            return NoticeAIAnalysis(
                is_permanent_local_signage_change_proposal=False,
                is_for_disabled_only=False,
                is_relevant_measure=False,
                summary="The notice has no PDF attachments to analyze.",
                evidence=[],
            )

        # Build the request payload with the notice context and all PDF attachments.
        payload = self._build_request_payload(notice)
        response_payload = self._post_responses_api(payload)

        # Parse the model's structured JSON output into the internal analysis model.
        output_text = self._extract_output_text(response_payload)
        if not output_text:
            raise ValueError("OpenAI response did not contain output_text.")
        analysis_data = json.loads(output_text)
        return NoticeAIAnalysis(
            is_permanent_local_signage_change_proposal=analysis_data["is_permanent_local_signage_change_proposal"],
            is_for_disabled_only=analysis_data["is_for_disabled_only"],
            is_relevant_measure=analysis_data["is_relevant_measure"],
            summary=analysis_data["summary"],
            evidence=analysis_data["evidence"],
        )

    def _build_request_payload(self, notice: Notice) -> dict:
        """Builds the Responses API payload for one notice and its PDF attachments."""

        # Start with a focused prompt that defines the legal and factual decision to make.
        content: list[dict] = [
            {
            "type": "input_text",
            "text": self._build_notice_prompt(notice),
            }
        ]

        # Add extracted attachment text instead of raw PDFs to keep token usage manageable.
        attachment_texts = self._build_attachment_text_blocks(notice)
        for attachment_text in attachment_texts:
            content.append(
                {
                    "type": "input_text",
                    "text": attachment_text,
                }
            )

        # Configure the request to return strict JSON matching the schema below.
        payload = {
            "model": self.model,
            "instructions": self.notice_analysis_instructions,
            "input": [
                {
                    "role": "user",
                    "content": content,
                }
            ],
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": "notice_measure_analysis",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "is_permanent_local_signage_change_proposal": {"type": "boolean"},
                            "is_for_disabled_only": {"type": "boolean"},
                            "is_relevant_measure": {"type": "boolean"},
                            "summary": {"type": "string"},
                            "evidence": {
                                "type": "array",
                                "items": {"type": "string"},
                            },
                        },
                        "required": [
                            "is_permanent_local_signage_change_proposal",
                            "is_for_disabled_only",
                            "is_relevant_measure",
                            "summary",
                            "evidence",
                        ],
                    },
                }
            },
        }

        # Only send reasoning controls to models that support them.
        if self._supports_reasoning_effort():
            payload["reasoning"] = {"effort": self.reasoning_effort}

        return payload

    def _post_responses_api(self, payload: dict) -> dict:
        """Posts one request to the OpenAI Responses API and returns the parsed JSON body."""

        # Send the request using the standard library to avoid adding new project dependencies.
        request = Request(
            self.responses_api_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urlopen(request) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            # Return the API error body in the exception so request problems are easy to debug.
            error_body = error.read().decode("utf-8", errors="replace")
            raise ValueError(f"OpenAI Responses API request failed: {error_body}") from error

    def _extract_output_text(self, response_payload: dict) -> str:
        """Extracts text output from either `output_text` or the structured output items."""

        # Prefer the convenience field when the API provides it directly.
        output_text = response_payload.get("output_text", "")
        if output_text:
            return output_text

        # Fall back to traversing the output items returned by the Responses API.
        for item in response_payload.get("output", []):
            for content_item in item.get("content", []):
                if content_item.get("type") == "output_text" and content_item.get("text"):
                    return content_item["text"]

        # Return an empty string when no textual output is present.
        return ""

    def _build_attachment_text_blocks(self, notice: Notice) -> list[str]:
        """Downloads attachments, extracts text, and prepares compact text blocks for the model."""

        # Collect extracted texts while enforcing a total size cap for one notice.
        remaining_chars = self.max_total_attachment_chars
        text_blocks: list[str] = []
        for attachment in notice.attachments:
            if remaining_chars <= 0:
                break

            # Extract text from the attachment and trim it to the remaining token budget.
            attachment_text = self._extract_attachment_text(attachment.url)
            attachment_text = attachment_text.strip()
            if not attachment_text:
                continue
            attachment_text = attachment_text[: min(self.max_attachment_chars, remaining_chars)]
            remaining_chars -= len(attachment_text)

            # Prefix each block with the attachment name so the model can cite its source.
            text_blocks.append(
                f"Attachment: {attachment.name}\n"
                f"Attachment URL: {attachment.url}\n"
                f"Extracted text:\n{attachment_text}"
            )

        # Return the extracted text blocks in the same order as the attachment list.
        return text_blocks

    def _build_notice_prompt(self, notice: Notice) -> str:
        """Builds the user-facing notice prompt from the central configuration template."""

        # Render the configured prompt template with the metadata available for this notice.
        return self.notice_analysis_text_template.format(
            title=notice.title,
            published_at=notice.published_at,
            author=notice.author,
            category=notice.category or "",
            detail_url=notice.detail_url,
        )

    def _extract_attachment_text(self, url: str) -> str:
        """Downloads one PDF attachment and extracts text from it with `pdftotext`."""

        # Download the PDF locally so it can be processed by the system text extraction tool.
        request = Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0",
            },
        )
        with urlopen(request) as response:
            pdf_bytes = response.read()

        # Write the PDF into a temporary file and convert it to plain text.
        with tempfile.NamedTemporaryFile(suffix=".pdf") as pdf_file:
            pdf_file.write(pdf_bytes)
            pdf_file.flush()
            completed = subprocess.run(
                ["pdftotext", pdf_file.name, "-"],
                check=True,
                capture_output=True,
            )

        # Decode the extracted text as UTF-8 with replacement for malformed byte sequences.
        return completed.stdout.decode("utf-8", errors="replace")

    def _supports_reasoning_effort(self) -> bool:
        """Returns whether the selected model supports the `reasoning.effort` parameter."""

        # Restrict the parameter to GPT-5 family models to avoid unsupported-model errors.
        return self.model.startswith("gpt-5")
