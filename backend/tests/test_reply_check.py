"""The last checks on a reply: plain text, no leaks, no echo, the right script, a sensible length."""
from app.ai.grounding import reply_problem
from app.ai.reply_check import MAX_CUSTOMER_CHARS, clean_reply
from app.ai.prompts import reply_prompt

INFO = "Kurs narxi 400 000 so'm. Dars 09:00 da boshlanadi."


def check(reply, message="narx qancha?", info=INFO):
    return clean_reply(reply, message, info, reply_problem)


def test_a_plain_grounded_answer_is_sent_as_it_is():
    assert check("Kurs narxi 400 000 so'm.") == "Kurs narxi 400 000 so'm."


def test_markdown_and_bullets_are_stripped_to_plain_text():
    assert check("**Narxi**: 400 000 so'm\n- dars 09:00 da") == "Narxi: 400 000 so'm dars 09:00 da"


def test_leaked_prompt_internals_are_never_sent():
    assert check('{"thought": "x", "reply": "400 000"}') is None
    assert check("Owner_info says 400 000") is None
    assert check("<conversation>400 000</conversation>") is None


def test_echoing_the_question_back_is_not_an_answer():
    assert check("Narx qancha?", "narx qancha") is None


def test_an_empty_or_symbol_only_reply_is_refused():
    assert check("   ") is None
    assert check("...!!!") is None


def test_a_cyrillic_question_gets_a_cyrillic_answer():
    assert check("Курс стоит 400 000 сум.", "сколько стоит курс?") == "Курс стоит 400 000 сум."
    assert check("Kurs narxi 400 000 so'm.", "сколько стоит курс?") is None


def test_a_latin_question_is_not_answered_in_cyrillic():
    assert check("Курс стоит 400 000 сум.", "narx qancha?") is None


def test_a_long_reply_is_cut_at_a_sentence_end():
    info = "Ha. " * 400  # enough facts for a long reply, no numbers involved
    long_reply = "Ha. " * 200  # about 600 characters
    cut = check(long_reply.strip(), "savol?", info)
    assert cut is not None and len(cut) <= MAX_CUSTOMER_CHARS and cut.endswith(".")


def test_an_ungrounded_number_is_still_refused():
    assert check("Narx 900 000 so'm.") is None


def test_the_prompt_forbids_markup_echo_and_leaks():
    system, _ = reply_prompt(INFO, [], "narx?")
    for phrase in ("no Markdown", "do not repeat the customer's message", "no JSON or tags"):
        assert phrase in system
