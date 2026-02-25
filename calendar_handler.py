"""
calendar_handler.py

Google Calendar API integration: find available tour slots and create events.
"""

import logging
import os
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/calendar"]


def _get_calendar_service(credentials_file: str, token_file: str):
    """Authenticate and return a Google Calendar API service object."""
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

    return build("calendar", "v3", credentials=creds)


class CalendarHandler:
    def __init__(self, credentials_file: str, token_file: str, calendar_id: str):
        self.calendar_id = calendar_id
        self.service = _get_calendar_service(credentials_file, token_file)

    def get_available_slots(
        self,
        duration_minutes: int,
        lookahead_days: int,
        available_hours: Tuple[int, int],
        available_days: List[int],
        buffer_minutes: int,
        slots_to_offer: int,
    ) -> List[Tuple[datetime, datetime]]:
        """
        Return up to `slots_to_offer` available time slots within the next
        `lookahead_days`, respecting existing calendar events and working hours.

        Returns a list of (start_datetime, end_datetime) tuples in UTC.
        """
        now = datetime.now(timezone.utc)
        end_window = now + timedelta(days=lookahead_days)

        # Fetch all existing events in the window
        events_result = (
            self.service.events()
            .list(
                calendarId=self.calendar_id,
                timeMin=now.isoformat(),
                timeMax=end_window.isoformat(),
                singleEvents=True,
                orderBy="startTime",
            )
            .execute()
        )
        existing_events = events_result.get("items", [])
        busy_ranges = self._extract_busy_ranges(existing_events)

        available_start_hour, available_end_hour = available_hours
        slots = []
        candidate = now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)

        while candidate < end_window and len(slots) < slots_to_offer:
            # Skip days outside available_days
            if candidate.weekday() not in available_days:
                candidate += timedelta(days=1)
                candidate = candidate.replace(
                    hour=available_start_hour, minute=0, second=0, microsecond=0
                )
                continue

            # Skip hours outside working hours
            if candidate.hour < available_start_hour:
                candidate = candidate.replace(
                    hour=available_start_hour, minute=0, second=0, microsecond=0
                )
                continue
            if candidate.hour >= available_end_hour:
                candidate += timedelta(days=1)
                candidate = candidate.replace(
                    hour=available_start_hour, minute=0, second=0, microsecond=0
                )
                continue

            slot_end = candidate + timedelta(minutes=duration_minutes)

            # Make sure slot doesn't go past end of work day
            if slot_end.hour > available_end_hour or (
                slot_end.hour == available_end_hour and slot_end.minute > 0
            ):
                candidate += timedelta(days=1)
                candidate = candidate.replace(
                    hour=available_start_hour, minute=0, second=0, microsecond=0
                )
                continue

            # Check for conflicts with existing events (including buffer)
            if not self._conflicts(candidate, slot_end, busy_ranges, buffer_minutes):
                slots.append((candidate, slot_end))
                candidate = slot_end + timedelta(minutes=buffer_minutes)
            else:
                candidate += timedelta(minutes=30)

        return slots

    def _extract_busy_ranges(self, events: list) -> List[Tuple[datetime, datetime]]:
        """Convert event list to a list of (start, end) datetime tuples."""
        ranges = []
        for event in events:
            start_raw = event["start"].get("dateTime") or event["start"].get("date")
            end_raw = event["end"].get("dateTime") or event["end"].get("date")
            try:
                start = datetime.fromisoformat(start_raw.replace("Z", "+00:00"))
                end = datetime.fromisoformat(end_raw.replace("Z", "+00:00"))
                ranges.append((start, end))
            except (ValueError, AttributeError):
                continue
        return ranges

    def _conflicts(
        self,
        slot_start: datetime,
        slot_end: datetime,
        busy_ranges: List[Tuple[datetime, datetime]],
        buffer_minutes: int,
    ) -> bool:
        """Return True if the proposed slot overlaps with any busy range (+ buffer)."""
        for busy_start, busy_end in busy_ranges:
            buffered_start = busy_start - timedelta(minutes=buffer_minutes)
            buffered_end = busy_end + timedelta(minutes=buffer_minutes)
            if slot_start < buffered_end and slot_end > buffered_start:
                return True
        return False

    def create_tour_event(
        self,
        start: datetime,
        end: datetime,
        attendee_email: str,
        attendee_name: str,
        property_address: str,
        agent_name: str,
    ) -> str:
        """
        Create a Google Calendar event for a property tour.
        Returns the event HTML link.
        """
        event_body = {
            "summary": f"Property Tour — {property_address}",
            "description": (
                f"In-person property tour scheduled by {agent_name}.\n"
                f"Property: {property_address}\n"
                f"Guest: {attendee_name} ({attendee_email})"
            ),
            "start": {"dateTime": start.isoformat(), "timeZone": "UTC"},
            "end": {"dateTime": end.isoformat(), "timeZone": "UTC"},
            "attendees": [{"email": attendee_email, "displayName": attendee_name}],
            "reminders": {
                "useDefault": False,
                "overrides": [
                    {"method": "email", "minutes": 60 * 24},  # 1 day before
                    {"method": "popup", "minutes": 30},
                ],
            },
        }

        created = (
            self.service.events()
            .insert(
                calendarId=self.calendar_id,
                body=event_body,
                sendUpdates="all",  # sends invite to attendees
            )
            .execute()
        )
        link = created.get("htmlLink", "")
        logger.info("Tour event created: %s", link)
        return link

    @staticmethod
    def format_slots_for_email(slots: List[Tuple[datetime, datetime]]) -> str:
        """Format a list of slots into a human-readable string for the email body."""
        if not slots:
            return "I'll be in touch shortly to find a time that works for both of us."

        lines = []
        for i, (start, end) in enumerate(slots, start=1):
            day = start.strftime("%A, %B %-d")
            time_range = f"{start.strftime('%-I:%M %p')} – {end.strftime('%-I:%M %p')}"
            lines.append(f"  {i}. {day} at {time_range}")

        return "\n".join(lines)
