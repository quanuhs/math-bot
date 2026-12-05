import os
import unittest
from unittest.mock import patch

from math_bot.config import Settings


class SettingsTests(unittest.TestCase):
    def test_from_env_accepts_community_short_name(self):
        with patch.dict(
            os.environ,
            {"VK_TOKEN": "token", "VK_GROUP_ID": "math-classroom"},
            clear=True,
        ):
            settings = Settings.from_env()

        self.assertEqual("math-classroom", settings.vk_group_id)


if __name__ == "__main__":
    unittest.main()
