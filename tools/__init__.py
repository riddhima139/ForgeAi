"""ForgeAI tools package. Registers available tools and selects relevant ones."""
from __future__ import annotations

from typing import List

from tools.calculator import CalculatorTool
from tools.csv_lookup import CsvLookupTool
from tools.date_tool import DateTool
from tools.weather_tool import WeatherTool
from tools.web_search_stub import WebSearchStub

REGISTRY = {
    "csv_lookup": CsvLookupTool(),
    "calculator": CalculatorTool(),
    "weather_api": WeatherTool(),
    "date_tool": DateTool(),
    "web_search": WebSearchStub(),
}


def execute_tool(name: str, arguments: dict) -> str:
    tool = REGISTRY.get(name)
    if tool is None:
        return f"[ERROR] Tool '{name}' not found in registry."
    return tool.run(arguments)


def select_relevant_tool_names(
    tool_allowlist: List[str],
    knowledge_sources: List[str],
    domain_text: str = "",
) -> List[str]:
    """
    Determine which tools from REGISTRY are genuinely relevant for the agent.
    Respects explicit allowlist entries (excluding 'none') and auto-detects
    csv_lookup when CSV files are present in knowledge_sources.
    """
    normalized = {t.strip().lower() for t in tool_allowlist if t and t.strip().lower() != "none"}
    relevant = [name for name in REGISTRY if name in normalized]

    # Auto-attach csv_lookup if CSV documents are part of the knowledge base
    has_csv = any(src.lower().endswith(".csv") for src in knowledge_sources)
    if has_csv and "csv_lookup" not in relevant:
        relevant.append("csv_lookup")

    # Auto-detect weather_api only if explicitly relevant to domain text and not disabled
    lower_text = domain_text.lower()
    if "weather" in lower_text and "weather_api" not in relevant:
        relevant.append("weather_api")

    return relevant
