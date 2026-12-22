import re

from app.bot.texts import MENU, TEXTS, menu_action

PLACEHOLDER = re.compile(r"\{(\w+)\}")


def test_languages_have_same_keys_and_placeholders():
    for lang in ("uz", "ru"):
        assert set(TEXTS[lang]) == set(TEXTS["en"])
        for key, text in TEXTS["en"].items():
            assert set(PLACEHOLDER.findall(TEXTS[lang][key])) == set(PLACEHOLDER.findall(text)), (lang, key)


def test_menu_labels_map_to_actions():
    for labels in MENU.values():
        for action, label in labels.items():
            assert menu_action(label) == action
