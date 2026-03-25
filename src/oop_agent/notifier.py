from __future__ import annotations

import smtplib
from dataclasses import dataclass
from email.message import EmailMessage

from .config import (
    EMAIL_RECIPIENT,
    EMAIL_SENDER,
    SMTP_HOST,
    SMTP_PASSWORD,
    SMTP_PORT,
    SMTP_USERNAME,
    SMTP_USE_STARTTLS,
)
from .models import AgentReport, Notice


@dataclass(slots=True)
class NoticeEmailNotifier:
    """Sends email alerts for relevant notices found by the agent."""

    recipient: str = EMAIL_RECIPIENT
    sender: str = EMAIL_SENDER
    smtp_host: str = SMTP_HOST
    smtp_port: int = SMTP_PORT
    smtp_username: str = SMTP_USERNAME
    smtp_password: str = SMTP_PASSWORD
    smtp_use_starttls: bool = SMTP_USE_STARTTLS

    def send_report(self, report: AgentReport) -> None:
        """Sends one summary email when the report contains relevant notices."""

        # Skip sending when there is nothing relevant to report.
        if not report.notices:
            return

        # Validate the SMTP and email configuration before attempting delivery.
        self._ensure_configured()

        # Build the email subject and body from the filtered relevant notices.
        message = EmailMessage()
        message["Subject"] = self._build_subject(report)
        message["From"] = self.sender
        message["To"] = self.recipient
        message.set_content(self._build_body(report))

        # Open the SMTP connection, optionally secure it, and send the message.
        with smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=30) as smtp:
            if self.smtp_use_starttls:
                smtp.starttls()
            if self.smtp_username:
                smtp.login(self.smtp_username, self.smtp_password)
            smtp.send_message(message)

    def _ensure_configured(self) -> None:
        """Validates that the notifier has enough configuration to send email."""

        # Require the recipient, sender, and SMTP host so email delivery is explicit.
        if not self.recipient:
            raise ValueError("NOTICE_EMAIL_RECIPIENT is not set.")
        if not self.sender:
            raise ValueError("NOTICE_EMAIL_SENDER is not set.")
        if not self.smtp_host:
            raise ValueError("NOTICE_SMTP_HOST is not set.")
        if self.smtp_username and not self.smtp_password:
            raise ValueError("NOTICE_SMTP_PASSWORD must be set when NOTICE_SMTP_USERNAME is used.")

    def _build_subject(self, report: AgentReport) -> str:
        """Builds the email subject for one report run."""

        # Include the count and target date so the inbox view is immediately informative.
        return (
            f"Praha 5 OOP: {report.ai_relevant_notices} relevantních zpráv"
            f"dne {report.target_date}"
        )

    def _build_body(self, report: AgentReport) -> str:
        """Builds the plain-text email body for the relevant notices in the report."""

        # Start with a compact report summary before listing each relevant notice.
        lines = [
            "Relevantní opatření obecné povahy byla nalezena.",
            "",
            f"Cílové datum: {report.target_date}",
            f"Zdroj RSS: {report.source_url}",
            f"Relevantní oznámení: {report.ai_relevant_notices}",
            "",
        ]

        # Append one detailed block for each relevant notice.
        for index, notice in enumerate(report.notices, start=1):
            lines.extend(self._build_notice_block(index, notice))
            lines.append("")

        return "\n".join(lines).strip()

    def _build_notice_block(self, index: int, notice: Notice) -> list[str]:
        """Builds one plain-text section for a single relevant notice."""

        # Expose the core notice metadata first so the reader can quickly identify the item.
        lines = [
            f"{index}. {notice.title}",
            f"Publikováno: {notice.published_at}",
            f"Autor: {notice.author}",
            f"Kategorie: {notice.category}",
            f"Detail URL: {notice.detail_url}",
        ]

        # Include attachment names and links when they are available.
        if notice.attachments:
            lines.append("Přílohy:")
            for attachment in notice.attachments:
                lines.append(f"- {attachment.name}: {attachment.url}")

        # Include the AI interpretation that triggered the alert.
        if notice.ai_analysis:
            lines.append("")
            lines.append("AI shrnutí:")
            lines.append(notice.ai_analysis.summary)
            lines.append("")
            lines.append("Hodnocení:")
            for evidence_item in notice.ai_analysis.evidence:
                lines.append(f"- {evidence_item}")

        return lines
