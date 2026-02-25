"""
reply_generator.py

Uses the Anthropic Claude API to:
  1. Classify incoming emails (inquiry type, tour request detection)
  2. Generate a reply that matches the agent's tone and style
"""

import logging
from dataclasses import dataclass
from typing import List, Optional, Tuple
from datetime import datetime

import anthropic

logger = logging.getLogger(__name__)

MODEL = "claude-sonnet-4-6"


@dataclass
class EmailAnalysis:
    """Result of analyzing an incoming inquiry email."""
    is_tour_request: bool           # Did the sender ask for a showing/tour?
    inquiry_summary: str            # One-line summary of what they're asking
    sender_name: str                # Best guess at the sender's first name


@dataclass
class ReplyResult:
    """The generated reply and supporting metadata."""
    body: str                       # Full email body to send
    analysis: EmailAnalysis


class ReplyGenerator:
    def __init__(self, api_key: str, agent_name: str):
        self.client = anthropic.Anthropic(api_key=api_key)
        self.agent_name = agent_name

    def analyze_email(self, email: dict) -> EmailAnalysis:
        """
        Use Claude to extract key facts from the incoming email:
        - Is it a tour request?
        - What are they asking about?
        - What's the sender's name?
        """
        prompt = f"""Analyze this incoming real estate inquiry email and respond with JSON only.

Sender: {email['sender']}
Subject: {email['subject']}
Body:
{email['body']}

Respond with this exact JSON format (no markdown, no explanation):
{{
  "is_tour_request": true or false,
  "inquiry_summary": "one sentence describing what they want",
  "sender_name": "first name only, or 'there' if unclear"
}}"""

        response = self.client.messages.create(
            model=MODEL,
            max_tokens=200,
            messages=[{"role": "user", "content": prompt}],
        )

        import json
        text = response.content[0].text.strip()
        try:
            data = json.loads(text)
            return EmailAnalysis(
                is_tour_request=bool(data.get("is_tour_request", False)),
                inquiry_summary=data.get("inquiry_summary", "General inquiry"),
                sender_name=data.get("sender_name", "there"),
            )
        except (json.JSONDecodeError, KeyError):
            logger.warning("Failed to parse email analysis JSON: %s", text)
            return EmailAnalysis(
                is_tour_request=False,
                inquiry_summary="General inquiry",
                sender_name="there",
            )

    def generate_reply(
        self,
        email: dict,
        analysis: EmailAnalysis,
        tone_block: str,
        available_slots: Optional[List[Tuple[datetime, datetime]]] = None,
        slots_text: str = "",
    ) -> str:
        """
        Generate a reply email body using Claude, matching the user's tone.

        If this is a tour request and slots are available, the reply will
        include the available times and ask the sender to pick one.
        """
        tour_instructions = ""
        if analysis.is_tour_request and slots_text:
            tour_instructions = f"""
IMPORTANT: The sender is asking for an in-person tour/showing. You MUST include these
available time slots in your reply and ask them to confirm one:

{slots_text}

After they confirm, I will send them a calendar invite.
"""

        system_prompt = f"""You are acting as {self.agent_name}, a real estate agent/property manager.
You are replying to an incoming inquiry on their behalf.

{tone_block}

RULES:
- Write ONLY the email body — no subject line, no "Subject:", no markdown
- Match the tone and style of the examples above exactly
- Be warm, professional, and helpful
- Sign off with just the agent's first name: {self.agent_name.split()[0]}
- Keep replies concise (3–6 short paragraphs max)
- Never make up specific property details, prices, or addresses not mentioned in the inquiry
- If you don't know something, say you'll follow up with more details
{tour_instructions}"""

        user_prompt = f"""Reply to this inquiry:

Sender: {email['sender']}
Subject: {email['subject']}
Their message:
{email['body']}

Summary of their ask: {analysis.inquiry_summary}
Their name: {analysis.sender_name}

Write the reply email body now:"""

        response = self.client.messages.create(
            model=MODEL,
            max_tokens=600,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )

        return response.content[0].text.strip()

    def generate(
        self,
        email: dict,
        tone_block: str,
        available_slots: Optional[List[Tuple[datetime, datetime]]] = None,
        slots_text: str = "",
    ) -> ReplyResult:
        """
        Full pipeline: analyze the email, then generate a reply.
        Returns a ReplyResult with the email body and analysis metadata.
        """
        logger.info("Analyzing email from: %s | Subject: %s", email["sender"], email["subject"])
        analysis = self.analyze_email(email)
        logger.info(
            "Analysis — tour_request=%s, summary=%s, name=%s",
            analysis.is_tour_request,
            analysis.inquiry_summary,
            analysis.sender_name,
        )

        body = self.generate_reply(
            email=email,
            analysis=analysis,
            tone_block=tone_block,
            available_slots=available_slots,
            slots_text=slots_text,
        )

        return ReplyResult(body=body, analysis=analysis)
