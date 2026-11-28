"""Date/time tool – returns current date, time, or day-offset calculations."""
from __future__ import annotations
from datetime import datetime, timedelta, timezone


class DateTool:
    name = "date_tool"
    description = (
        "Returns the current date/time or computes a date offset. "
        "Useful for 'how many days until X' or 'what date is N days from now'."
    )
    parameters = {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": ["current_date", "offset_days"],
                "description": "'current_date' returns today's date; "
                               "'offset_days' adds/subtracts days from today.",
            },
            "days": {
                "type": "integer",
                "description": "Number of days to add (positive) or subtract (negative). Required for offset_days.",
            },
        },
        "required": ["action"],
    }

    def run(self, arguments: dict) -> str:
        action = arguments.get("action", "current_date")
        if action == "current_date":
            return f"Today is {datetime.now(timezone.utc).strftime('%A, %d %B %Y')} (UTC)."
        elif action == "offset_days":
            days = int(arguments.get("days", 0))
            target = datetime.now(timezone.utc) + timedelta(days=days)
            direction = "from now" if days >= 0 else "ago"
            return (
                f"{abs(days)} days {direction} is "
                f"{target.strftime('%A, %d %B %Y')} (UTC)."
            )
        return "[date_tool] Unknown action."

    def openai_schema(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }
