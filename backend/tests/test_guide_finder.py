"""The "What do you want to do?" chapter must point at buttons that really exist."""
from app.bot.guide import _NEEDS, GUIDE
from app.bot.texts import menu_action
from app.bot.ui_texts import MENU_LABELS, SECTION_OF


def test_finder_is_the_second_chapter_in_every_language():
    assert list(GUIDE)[:2] == ["start", "finder"]
    assert all(lang in GUIDE["finder"] for lang in ("uz", "ru", "en"))


def test_every_finder_path_is_a_real_button_in_every_language():
    for lang, index in (("uz", 0), ("ru", 1), ("en", 2)):
        body = GUIDE["finder"][lang][1]
        for _, action in _NEEDS:
            button = MENU_LABELS[action][index]
            assert button in body, (lang, action)
            assert menu_action(button) == action, (lang, action)
            category = SECTION_OF.get(action)
            if category:  # a button inside a category: the category must be a real button too
                assert menu_action(MENU_LABELS[category][index]) == category


def test_questions_is_a_main_button_and_the_guide_says_so():
    assert SECTION_OF.get("questions") is None
    assert "📥 Savollar" in GUIDE["questions"]["uz"][1]
