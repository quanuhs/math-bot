from dataclasses import dataclass
from typing import List, Optional


@dataclass(frozen=True)
class Button:
    label: str
    action: str
    color: str = "primary"


Keyboard = List[List[Button]]
PAGE_SIZE = 8


def button(label, action, color="primary"):
    return Button(label=str(label), action=action, color=color)


def list_keyboard(
    items,
    action_prefix,
    page=0,
    label_key="name",
    id_key="id",
    page_size=PAGE_SIZE,
    page_action=None,
    color_key=None,
    numbered=False,
):
    start = max(0, page) * page_size
    page_items = items[start : start + page_size]
    item_buttons = [
        button(
            str(index + 1) if numbered else item[label_key],
            "{} {}".format(action_prefix, item[id_key]),
            item.get(color_key, "secondary") if color_key else "secondary",
        )
        for index, item in enumerate(page_items)
    ]
    if numbered:
        rows = [
            item_buttons[index : index + 4]
            for index in range(0, len(item_buttons), 4)
        ]
    else:
        rows = [[item_button] for item_button in item_buttons]
    navigation = []
    navigation_action = page_action or action_prefix
    if page > 0:
        navigation.append(button("<--", "{}-goto_{}".format(navigation_action, page - 1), "negative"))
    if start + page_size < len(items):
        navigation.append(button("-->", "{}-goto_{}".format(navigation_action, page + 1), "positive"))
    if navigation:
        rows.append(navigation)
    return rows


def numbered_list_text(items, page=0, label_key="name", page_size=PAGE_SIZE):
    start = max(0, page) * page_size
    page_items = items[start : start + page_size]
    return "\n".join(
        "{}. {}".format(index + 1, item[label_key])
        for index, item in enumerate(page_items)
    )
