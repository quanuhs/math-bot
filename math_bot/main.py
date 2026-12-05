import logging

import vk_api

from .config import Settings
from .database import build_database, initialize_database
from .handlers import BotHandler
from .vk import VKTransport


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    settings = Settings.from_env()
    engine, session_factory = build_database(settings.database_url)
    initialize_database(engine)
    transport = VKTransport(settings.vk_token, settings.vk_group_id)
    handler = BotHandler(session_factory, transport, settings.admin_ids)
    logging.getLogger(__name__).info("VK classroom bot started")

    for event in transport.listen():
        if not transport.is_message_event(event):
            continue
        try:
            handler.handle(transport.message_from_event(event))
        except vk_api.ApiError:
            logging.getLogger(__name__).exception("VK API request failed")
        except Exception:
            logging.getLogger(__name__).exception("Unexpected error while processing VK event")


if __name__ == "__main__":
    main()
