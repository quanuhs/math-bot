import unittest
from unittest.mock import Mock, patch

from math_bot.vk import VKTransport


class VKTransportTests(unittest.TestCase):
    @patch("math_bot.vk.VkBotLongPoll")
    @patch("math_bot.vk.vk_api.VkApi")
    def test_resolves_community_short_name_before_starting_longpoll(
        self, vk_api_constructor, longpoll_constructor
    ):
        api = Mock()
        api.groups.getById.return_value = [{"id": 123456}]
        vk_api_constructor.return_value.get_api.return_value = api

        VKTransport("token", "math-classroom")

        api.groups.getById.assert_called_once_with(group_id="math-classroom")
        longpoll_constructor.assert_called_once_with(api._vk, 123456)

    @patch("math_bot.vk.VkBotLongPoll")
    @patch("math_bot.vk.vk_api.VkApi")
    def test_numeric_community_id_skips_lookup(
        self, vk_api_constructor, longpoll_constructor
    ):
        api = Mock()
        vk_api_constructor.return_value.get_api.return_value = api

        VKTransport("token", "123456")

        api.groups.getById.assert_not_called()
        longpoll_constructor.assert_called_once_with(api._vk, 123456)


if __name__ == "__main__":
    unittest.main()
