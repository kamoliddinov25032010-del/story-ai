import re
from types import SimpleNamespace

import pytest

from app.bot.texts import SLOGAN, TEXTS, format_usage, format_variants, menu_action, t

PLACEHOLDER = re.compile(r"\{(\w+)\}")


def test_every_language_has_every_key():
    keys = set(TEXTS["en"])
    for lang, table in TEXTS.items():
        assert set(table) == keys, lang


def test_placeholders_match_across_languages():
    for key in TEXTS["en"]:
        expected = set(PLACEHOLDER.findall(TEXTS["en"][key]))
        for lang in ("uz", "ru"):
            assert set(PLACEHOLDER.findall(TEXTS[lang][key])) == expected, (lang, key)


@pytest.mark.parametrize("lang", ["uz", "ru", "en"])
def test_texts_format_without_error(lang):
    assert SLOGAN[lang] in t(lang, "welcome", name="Ali", slogan=SLOGAN[lang])
    assert "29 900" in t(lang, "premium", pro="29 900", business="79 900")
    assert "{" not in t(lang, "settings", language="x", plan="Free", usage="-")


def test_unknown_language_falls_back():
    assert t("fr", "help") == t("uz", "help")


def test_menu_labels_map_to_actions_in_every_language():
    assert menu_action("💡 G'oyalar") == menu_action("💡 Идеи") == menu_action("💡 Ideas") == "ideas"
    assert menu_action("hello") is None


def test_variants_carry_hashtags():
    assert format_variants(["a", "b"], ["#x"]) == ["a\n\n#x", "b\n\n#x"]


def test_usage_skips_unavailable_features():
    snap = {"features": {"ideas": {"used": 1, "limit": 5}, "reel": {"used": 0, "limit": 0}}}
    assert format_usage(snap, "en") == "• Ideas: 1/5"
