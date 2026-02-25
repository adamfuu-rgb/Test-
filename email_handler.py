"""
email_handler.py

Gmail API integration: read unread inquiries, send replies, and save drafts.
"""

import base64
import logging
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

logger = logging.getLogger(__name__)

# Gmail API scopes needed
SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.modify",  # for labels + drafts
]


def _get_gmail_service(credentials_file: str, token_file: str):
    """Authenticate and return a Gmail API service object."""
    creds = None

    if os.path.exists(token_file):
        creds = Credentials.from_authorized_user_file(token_file, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(credentials_file, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(token_file, "w") as f:
            f.write(creds.to_json())

    return build("gmail", "v1", credentials=creds)


class EmailHandler:
    def __init__(self, credentials_file: str, token_file: str, agent_email: str):
        self.agent_email = agent_email
        self.service = _get_gmail_service(credentials_file, token_file)

    def _get_or_create_label(self, label_name: str) -> str:
        """Return the label ID for `label_name`, creating it if it doesn't exist."""
        labels = self.service.users().labels().list(userId="me").execute()
        for label in labels.get("labels", []):
            if label["name"] == label_name:
                return label["id"]

        # Create the label
        created = (
            self.service.users()
            .labels()
            .create(userId="me", body={"name": label_name, "labelListVisibility": "labelShow"})
            .execute()
        )
        logger.info("Created Gmail label: %s", label_name)
        return created["id"]

    def fetch_unprocessed_emails(self, watch_label: str, processed_label: str) -> list:
        """
        Fetch unread emails in `watch_label` that haven't been tagged with
        `processed_label` yet. Returns a list of parsed email dicts.
        """
        processed_label_id = self._get_or_create_label(processed_label)

        # Query: unread, in the right label, not yet processed
        query = f"is:unread label:{watch_label} -label:{processed_label}"
        result = (
            self.service.users()
            .messages()
            .list(userId="me", q=query, maxResults=20)
            .execute()
        )

        messages = result.get("messages", [])
        emails = []
        for msg_ref in messages:
            msg = (
                self.service.users()
                .messages()
                .get(userId="me", id=msg_ref["id"], format="full")
                .execute()
            )
            parsed = self._parse_message(msg)
            if parsed:
                emails.append(parsed)

        logger.info("Fetched %d unprocessed email(s).", len(emails))
        return emails

    def _parse_message(self, msg: dict) -> Optional[dict]:
        """Extract useful fields from a raw Gmail message."""
        headers = {h["name"]: h["value"] for h in msg["payload"].get("headers", [])}
        subject = headers.get("Subject", "(no subject)")
        sender = headers.get("From", "")
        message_id = headers.get("Message-ID", "")
        thread_id = msg.get("threadId", "")
        gmail_id = msg["id"]

        body = self._extract_body(msg["payload"])
        if not body:
            return None

        return {
            "gmail_id": gmail_id,
            "thread_id": thread_id,
            "message_id": message_id,
            "subject": subject,
            "sender": sender,
            "body": body,
        }

    def _extract_body(self, payload: dict) -> str:
        """Recursively extract plain-text body from a Gmail message payload."""
        mime_type = payload.get("mimeType", "")

        if mime_type == "text/plain":
            data = payload.get("body", {}).get("data", "")
            if data:
                return base64.urlsafe_b64decode(data).decode("utf-8", errors="replace")

        if mime_type in ("multipart/alternative", "multipart/mixed", "multipart/related"):
            for part in payload.get("parts", []):
                text = self._extract_body(part)
                if text:
                    return text

        return ""

    def mark_as_processed(self, gmail_id: str, processed_label: str):
        """Apply the processed label and mark the email as read."""
        processed_label_id = self._get_or_create_label(processed_label)
        self.service.users().messages().modify(
            userId="me",
            id=gmail_id,
            body={
                "addLabelIds": [processed_label_id],
                "removeLabelIds": ["UNREAD"],
            },
        ).execute()

    def send_reply(self, email: dict, reply_body: str):
        """Send a reply email to the original sender."""
        to_address = email["sender"]
        subject = email["subject"]
        if not subject.startswith("Re:"):
            subject = f"Re: {subject}"

        message = MIMEMultipart("alternative")
        message["To"] = to_address
        message["From"] = self.agent_email
        message["Subject"] = subject
        message["In-Reply-To"] = email["message_id"]
        message["References"] = email["message_id"]
        message.attach(MIMEText(reply_body, "plain"))

        raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
        self.service.users().messages().send(
            userId="me",
            body={"raw": raw, "threadId": email["thread_id"]},
        ).execute()
        logger.info("Reply sent to: %s | Subject: %s", to_address, subject)

    def save_draft(self, email: dict, reply_body: str):
        """Save a reply as a Gmail draft instead of sending it."""
        to_address = email["sender"]
        subject = email["subject"]
        if not subject.startswith("Re:"):
            subject = f"Re: {subject}"

        message = MIMEMultipart("alternative")
        message["To"] = to_address
        message["From"] = self.agent_email
        message["Subject"] = subject
        message["In-Reply-To"] = email["message_id"]
        message["References"] = email["message_id"]
        message.attach(MIMEText(reply_body, "plain"))

        raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
        self.service.users().drafts().create(
            userId="me",
            body={"message": {"raw": raw, "threadId": email["thread_id"]}},
        ).execute()
        logger.info("Draft saved for: %s | Subject: %s", to_address, subject)
