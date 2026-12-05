import json
import secrets

import vk_api
from vk_api.bot_longpoll import VkBotEventType, VkBotLongPoll


class VKTransport:
    platform = "vk"

    def __init__(self, token, group_id):
        self.api = vk_api.VkApi(token=token).get_api()
        self.longpoll = VkBotLongPoll(self.api._vk, group_id)

    def send(self, user_id, text, buttons=None, forward_ids=None):
        params = {
            "user_id": int(user_id),
            "message": text,
            "random_id": secrets.randbelow(2**31 - 1),
        }
        if buttons:
            params["keyboard"] = json.dumps(
                {
                    "inline": True,
                    "buttons": [
                        [
                            {
                                "action": {
                                    "type": "text",
                                    "label": button.label,
                                    "payload": json.dumps(button.action, ensure_ascii=False),
                                },
                                "color": button.color,
                            }
                            for button in row
                        ]
                        for row in buttons
                    ],
                },
                ensure_ascii=False,
            )
        if forward_ids:
            params["forward_messages"] = ",".join(str(message_id) for message_id in forward_ids)
        self.api.messages.send(**params)

    def listen(self):
        return self.longpoll.listen()

    @staticmethod
    def message_from_event(event):
        event_object = event.object
        message = getattr(event_object, "message", None)
        if message is None and isinstance(event_object, dict):
            message = event_object.get("message", event_object)
        if message is None:
            message = event_object

        def value(key, default=None):
            if isinstance(message, dict):
                return message.get(key, default)
            return getattr(message, key, default)

        payload = value("payload")
        attachments = value("attachments", []) or []
        return {
            "user_id": value("from_id"),
            "message_id": value("id"),
            "text": value("text", "") or "",
            "payload": payload,
            "attachments": attachments,
        }

    @staticmethod
    def is_message_event(event):
        return event.type == VkBotEventType.MESSAGE_NEW
