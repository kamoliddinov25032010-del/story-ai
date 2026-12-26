"""Reply grounding: every number, time, link and promise in a reply must be written in the owner's info."""
from app.ai.grounding import reply_problem

INFO = "Kurs narxi 100 000 so'm. Ish vaqti 9:00 dan 18:00 gacha. Tel: +998 90 123 45 67. Sayt: https://owner.uz"


def test_a_number_is_not_grounded_by_a_longer_number_that_contains_it():
    assert reply_problem("Narx 10 000 so'm", INFO) is not None  # "10000" is only a part of "100000"
    assert reply_problem("Narx 1000 so'm", INFO) is not None


def test_the_real_price_and_phone_pass():
    assert reply_problem("Narx 100 000 so'm", INFO) is None
    assert reply_problem("Tel: +998 90 123 45 67", INFO) is None


def test_times_are_compared_by_value():
    assert reply_problem("Ochilish 09:00 da", INFO) is None      # same time, written with a leading zero
    assert reply_problem("Ochilish 9:30 da", INFO) is not None   # invented time


def test_promise_words_need_to_come_from_the_owner():
    assert reply_problem("Sizga 20% chegirma bor", INFO) is not None
    assert reply_problem("Kafolat beramiz", INFO) is not None
    assert reply_problem("Chegirma 10% yozgi kursga", "Chegirma 10% yozgi kursga") is None
    assert reply_problem("Feel free to ask!", INFO) is None      # ordinary phrase, not a promise


def test_a_link_is_checked_by_host_not_by_prefix():
    assert reply_problem("Batafsil: https://evil.example", INFO) is not None
    assert reply_problem("Batafsil: https://owner.uz/kurs", INFO) is None
    assert reply_problem("Kanal @spam_bot", INFO) is not None
    assert reply_problem("Kanal t.me/spam_channel", INFO) is not None
