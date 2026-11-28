"""Unit tests for ForgeAI tools registry, CSV lookup, calculator, weather API, and date tool."""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import io
import json
from unittest.mock import patch, MagicMock

import config
from tools import REGISTRY, execute_tool, select_relevant_tool_names


class TestToolRegistry:
    def test_registry_has_required_tools(self):
        for name in ("csv_lookup", "calculator", "weather_api", "date_tool"):
            assert name in REGISTRY, f"Missing tool: {name}"

    def test_execute_unknown_tool_returns_error(self):
        out = execute_tool("nonexistent_tool", {})
        assert "not found" in out.lower()

    def test_select_relevant_tools_attaches_only_relevant(self):
        # CSV knowledge source auto-attaches csv_lookup, does not attach weather_api
        selected = select_relevant_tool_names(
            tool_allowlist=["calculator"],
            knowledge_sources=["parts.csv"],
            domain_text="Inventory catalog assistant",
        )
        assert "calculator" in selected
        assert "csv_lookup" in selected
        assert "weather_api" not in selected
        assert "date_tool" not in selected

    def test_select_relevant_tools_none_excludes_allowlist(self):
        selected = select_relevant_tool_names(
            tool_allowlist=["none"],
            knowledge_sources=["guide.pdf"],
            domain_text="Static policy Q&A",
        )
        assert selected == []


class TestCsvLookupTool:
    def test_csv_lookup_finds_matching_row(self, tmp_path, monkeypatch):
        monkeypatch.setattr(config, "DATA_DIR", tmp_path)
        csv_dir = tmp_path / "sess99" / "csv"
        csv_dir.mkdir(parents=True)
        (csv_dir / "inventory.csv").write_text(
            "sku,item,qty\nA100,Valve Gasket,12\nB200,Fuel Filter,5\n",
            encoding="utf-8",
        )

        out = execute_tool("csv_lookup", {"query": "Gasket", "session_id": "sess99"})
        assert "Valve Gasket" in out
        assert "A100" in out

    def test_csv_lookup_column_filter_and_no_match(self, tmp_path, monkeypatch):
        monkeypatch.setattr(config, "DATA_DIR", tmp_path)
        csv_dir = tmp_path / "sess99" / "csv"
        csv_dir.mkdir(parents=True)
        (csv_dir / "inventory.csv").write_text(
            "sku,item,qty\nA100,Valve Gasket,12\n",
            encoding="utf-8",
        )

        out = execute_tool("csv_lookup", {"query": "MissingItem", "session_id": "sess99"})
        assert "no rows matching" in out.lower()


class TestCalculatorAndDateTools:
    def test_calculator_evaluates_arithmetic(self):
        assert "42" in execute_tool("calculator", {"expression": "(10 + 11) * 2"})

    def test_date_tool_current_date_and_offset(self):
        cur = execute_tool("date_tool", {"action": "current_date"})
        assert "Today is" in cur
        off = execute_tool("date_tool", {"action": "offset_days", "days": 5})
        assert "5 days from now" in off


class TestWeatherTool:
    def test_weather_api_parses_open_meteo_response(self):
        geo_payload = json.dumps({
            "results": [{"latitude": 51.5, "longitude": -0.12, "name": "London", "country": "United Kingdom"}]
        }).encode("utf-8")
        wx_payload = json.dumps({
            "current_weather": {"temperature": 16.5, "windspeed": 12.0, "weathercode": 2}
        }).encode("utf-8")

        mock_resp_geo = MagicMock()
        mock_resp_geo.read.return_value = geo_payload
        mock_resp_geo.__enter__.return_value = mock_resp_geo

        mock_resp_wx = MagicMock()
        mock_resp_wx.read.return_value = wx_payload
        mock_resp_wx.__enter__.return_value = mock_resp_wx

        with patch("tools.weather_tool.urllib.request.urlopen", side_effect=[mock_resp_geo, mock_resp_wx]):
            out = execute_tool("weather_api", {"location": "London"})

        assert "London" in out
        assert "Partly cloudy" in out
        assert "16.5°C" in out

    def test_weather_api_handles_network_error(self):
        with patch("tools.weather_tool.urllib.request.urlopen", side_effect=OSError("offline")):
            out = execute_tool("weather_api", {"location": "London"})
        assert "weather_api error" in out
