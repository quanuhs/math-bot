import os
from dataclasses import dataclass
from typing import List


@dataclass(frozen=True)
class Settings:
    vk_token: str
    vk_group_id: int
    database_url: str
    admin_ids: List[int]

    @classmethod
    def from_env(cls):
        token = os.environ.get("VK_TOKEN") or os.environ.get("key")
        group_id = os.environ.get("VK_GROUP_ID") or os.environ.get("group_id")
        database_url = (
            os.environ.get("DATABASE_URL")
            or os.environ.get("CLEARDB_DATABASE_URL")
            or "sqlite:///math_bot.sqlite3"
        )
        if not token:
            raise RuntimeError("Set VK_TOKEN (or the legacy key variable).")
        if not group_id:
            raise RuntimeError("Set VK_GROUP_ID (or the legacy group_id variable).")

        admins = os.environ.get("ADMIN_IDS", "137155471,570073")
        try:
            admin_ids = [int(value.strip()) for value in admins.split(",") if value.strip()]
            parsed_group_id = int(group_id)
        except ValueError as error:
            raise RuntimeError("VK_GROUP_ID and ADMIN_IDS must contain integers.") from error

        return cls(
            vk_token=token,
            vk_group_id=parsed_group_id,
            database_url=database_url,
            admin_ids=admin_ids,
        )
