from dataclasses import dataclass
from typing import List, Optional


@dataclass(frozen=True)
class Button:
    label: str
    action: str
    color: str = "primary"


Keyboard = List[List[Button]]


def button(label, action, color="primary"):
    return Button(label=str(label), action=action, color=color)


def list_keyboard(
    items,
    action_prefix,
    page=0,
    label_key="name",
    id_key="id",
    page_size=8,
    page_action=None,
    color_key=None,
):
    start = max(0, page) * page_size
    page_items = items[start : start + page_size]
    rows = [
        [
            button(
                item[label_key],
                "{} {}".format(action_prefix, item[id_key]),
                item.get(color_key, "secondary") if color_key else "secondary",
            )
        ]
        for item in page_items
    ]
    navigation = []
    navigation_action = page_action or action_prefix
    if page > 0:
        navigation.append(button("<--", "{}-goto_{}".format(navigation_action, page - 1), "negative"))
    if start + page_size < len(items):
        navigation.append(button("-->", "{}-goto_{}".format(navigation_action, page + 1), "positive"))
    if navigation:
        rows.append(navigation)
    return rows
