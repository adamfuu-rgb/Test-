"""
agent.py

Main orchestrator: polls Gmail for new inquiries, generates AI replies in the
agent's tone, handles tour scheduling via Google Calendar, and either sends
replies automatically or saves them as drafts.

Usage:
    python agent.py
"""

import logging
import os
import time
from typing import Optional

import yaml
from dotenv import load_dotenv

from calendar_handler import CalendarHandler
from email_handler import EmailHandler
from reply_generator import ReplyGenerator
from tone_loader import build_tone_block, load_examples

# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Config loading
# ---------------------------------------------------------------------------

def load_config(config_path: str = "config.yaml") -> dict:
    with open(config_path, "r") as f:
        return yaml.safe_load(f)


def require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise EnvironmentError(
            f"Required environment variable '{name}' is not set. "
            f"Check your .env file."
        )
    return value


# ---------------------------------------------------------------------------
# Core processing
# ---------------------------------------------------------------------------

def process_email(
    email: dict,
    email_handler: EmailHandler,
    calendar_handler: CalendarHandler,
    reply_generator: ReplyGenerator,
    tone_block: str,
    config: dict,
    auto_send: bool,
    processed_label: str,
):
    """Process a single incoming inquiry email end-to-end."""
    cfg_tour = config["tour_scheduling"]
    cfg_prop = config["property"]

    logger.info("Processing email from %s: %s", email["sender"], email["subject"])

    # Step 1: Analyze the email and look for tour requests
    result = reply_generator.generate(email=email, tone_block=tone_block)

    slots = []
    slots_text = ""

    if result.analysis.is_tour_request:
        logger.info("Tour request detected — fetching available calendar slots.")
        slots = calendar_handler.get_available_slots(
            duration_minutes=cfg_tour["duration_minutes"],
            lookahead_days=cfg_tour["lookahead_days"],
            available_hours=(
                cfg_tour["available_hours"]["start"],
                cfg_tour["available_hours"]["end"],
            ),
            available_days=cfg_tour["available_days"],
            buffer_minutes=cfg_tour["buffer_minutes"],
            slots_to_offer=cfg_tour["slots_to_offer"],
        )
        slots_text = CalendarHandler.format_slots_for_email(slots)

        # Regenerate the reply now that we have tour slots to include
        result = reply_generator.generate(
            email=email,
            tone_block=tone_block,
            available_slots=slots,
            slots_text=slots_text,
        )

    # Step 2: Send or save draft
    if auto_send:
        email_handler.send_reply(email, result.body)
        logger.info("Reply sent.")
    else:
        email_handler.save_draft(email, result.body)
        logger.info("Draft saved for review.")

    # Step 3: Mark the email as processed so we don't reply again
    email_handler.mark_as_processed(email["gmail_id"], processed_label)

    logger.info("Done processing email from %s.", email["sender"])


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

def run():
    load_dotenv()

    # Load config
    config = load_config()
    cfg_agent = config["agent"]
    cfg_prop = config["property"]

    # Read environment variables
    api_key = require_env("ANTHROPIC_API_KEY")
    agent_email = require_env("AGENT_EMAIL")
    credentials_file = require_env("GOOGLE_CREDENTIALS_FILE")
    token_file = require_env("GOOGLE_TOKEN_FILE")
    calendar_id = require_env("GOOGLE_CALENDAR_ID")
    agent_name = os.environ.get("AGENT_NAME") or cfg_prop.get("agent_name", "Agent")
    auto_send = os.environ.get("AUTO_SEND", "false").lower() == "true"

    # Initialise handlers
    logger.info("Initialising agent: %s <%s>", agent_name, agent_email)
    email_handler = EmailHandler(credentials_file, token_file, agent_email)
    calendar_handler = CalendarHandler(credentials_file, token_file, calendar_id)
    reply_generator = ReplyGenerator(api_key=api_key, agent_name=agent_name)

    # Load tone examples once at startup
    tone_examples = load_examples(
        cfg_agent["history_file"],
        count=cfg_agent["tone_examples_count"],
    )
    tone_block = build_tone_block(tone_examples)
    if tone_examples:
        logger.info("Loaded %d tone example(s) from %s.", len(tone_examples), cfg_agent["history_file"])
    else:
        logger.warning(
            "No tone examples loaded. Replies will use a generic real estate agent tone. "
            "Add your past emails to %s for better results.",
            cfg_agent["history_file"],
        )

    watch_label = cfg_agent["watch_label"]
    processed_label = cfg_agent["processed_label"]
    poll_interval = cfg_agent["poll_interval_seconds"]

    logger.info(
        "Agent running. Watching label '%s' every %ds. auto_send=%s",
        watch_label,
        poll_interval,
        auto_send,
    )

    while True:
        try:
            emails = email_handler.fetch_unprocessed_emails(watch_label, processed_label)

            for email in emails:
                try:
                    process_email(
                        email=email,
                        email_handler=email_handler,
                        calendar_handler=calendar_handler,
                        reply_generator=reply_generator,
                        tone_block=tone_block,
                        config=config,
                        auto_send=auto_send,
                        processed_label=processed_label,
                    )
                except Exception as exc:
                    logger.error(
                        "Error processing email %s: %s",
                        email.get("gmail_id", "?"),
                        exc,
                        exc_info=True,
                    )

        except KeyboardInterrupt:
            logger.info("Shutting down agent.")
            break
        except Exception as exc:
            logger.error("Error in main loop: %s", exc, exc_info=True)

        logger.info("Sleeping %ds until next poll...", poll_interval)
        time.sleep(poll_interval)


if __name__ == "__main__":
    run()
