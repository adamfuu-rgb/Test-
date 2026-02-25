"""
tone_loader.py

Reads the user's past email history file and extracts example replies
to use as few-shot examples when prompting Claude for tone matching.
"""

import os
import random
import logging
from typing import List

logger = logging.getLogger(__name__)


def load_examples(history_file: str, count: int = 5) -> List[str]:
    """
    Load `count` random email examples from the history file.

    The file should contain past email bodies separated by lines of dashes (---).
    Returns a list of example email strings to embed in the AI prompt.
    """
    if not os.path.exists(history_file):
        logger.warning(
            "History file not found: %s. Agent will reply without tone examples.",
            history_file,
        )
        return []

    with open(history_file, "r", encoding="utf-8") as f:
        raw = f.read()

    # Split on separator lines (one or more dashes on their own line)
    sections = [s.strip() for s in raw.split("---") if s.strip()]

    if not sections:
        logger.warning("History file is empty or has no valid sections: %s", history_file)
        return []

    # Return a random sample so the prompt doesn't always show the same examples
    sample_size = min(count, len(sections))
    return random.sample(sections, sample_size)


def build_tone_block(examples: List[str]) -> str:
    """
    Format the tone examples into a block of text suitable for embedding
    in the Claude system prompt.
    """
    if not examples:
        return ""

    lines = ["Here are examples of how I write emails. Match my tone exactly:\n"]
    for i, example in enumerate(examples, start=1):
        lines.append(f"--- Example {i} ---")
        lines.append(example)
        lines.append("")

    return "\n".join(lines)
