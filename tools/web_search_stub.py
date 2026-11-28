"""Web search stub – returns a canned response for demo/testing.
In production, replace .run() with a real search API call."""
from __future__ import annotations


class WebSearchStub:
    name = "web_search"
    description = "Searches the web for current information. (Stub – returns simulated results.)"
    parameters = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "The search query string.",
            }
        },
        "required": ["query"],
    }

    def run(self, arguments: dict) -> str:
        query = arguments.get("query", "")
        return (
            f"[Web Search Stub] Query: '{query}'\n"
            "This is a demonstration stub. In production, wire this to a real "
            "search API (Bing, Google, Serper, etc.). No live results returned."
        )

    def openai_schema(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }
