import unittest
from unittest.mock import Mock

from src.ai.dashboard_agent_base import DashboardAgentBase


class DashboardAgentContextToolTests(unittest.TestCase):
    def setUp(self):
        self.store = Mock()
        self.automation = Mock()
        self.automation.home.devices = {}
        self.automation.home.get_home_state.return_value = {}
        self.agent = DashboardAgentBase(self.automation, self.store)

    def test_activity_history_tool_uses_requested_date_range(self):
        self.store.get_activity_history.return_value = [
            {"predicted_activity": "SITTING"}
        ]

        result = self.agent._execute_tool(
            "get_activity_history",
            {"start_date": "2026-12-10", "end_date": "2026-12-11"},
        )

        self.store.get_activity_history.assert_called_once_with(
            "2026-12-10",
            "2026-12-11",
        )
        self.assertEqual(result["timezone"], "Asia/Seoul")
        self.assertEqual(len(result["predictions"]), 1)

    def test_time_tool_returns_seoul_date_and_time(self):
        result = self.agent._execute_tool("get_current_time", {})

        self.assertEqual(result["timezone"], "Asia/Seoul")
        self.assertRegex(result["date"], r"^\d{4}-\d{2}-\d{2}$")
        self.assertRegex(result["time"], r"^\d{2}:\d{2}:\d{2}$")

if __name__ == "__main__":
    unittest.main()
