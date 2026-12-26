"""Business profiles (soha): an education centre, a shop, a clinic, a beauty salon, or anything else.

A profile decides three things: the knowledge template offered on setup, the business context the AI
reads (so it uses the right words: "kurs" for a learning centre, "qabul" for a clinic), and an optional
greeting for new customers. A group can have its own profile; "" means the owner's profile is used.

Nothing here sends a message by itself. The greeting goes out only when the owner switched it on.
"""
from __future__ import annotations

from app.bot.engagement import TEMPLATES

PROFILES = {
    "education": {
        "title": ("O'quv markaz", "Учебный центр", "Learning centre"),
        "template": "1",
        "kind": "a learning centre: courses, lessons, schedule, trial lesson and enrolment",
        "greeting": ("Assalomu alaykum! Kurslarimiz haqida savolingiz bo'lsa yozing, tez javob beramiz.",
                     "Здравствуйте! Если есть вопросы о курсах, напишите — ответим быстро.",
                     "Hello! Write us any question about our courses and we will reply quickly."),
    },
    "shop": {
        "title": ("Do'kon", "Магазин", "Shop"),
        "template": "3",
        "kind": "a shop: products, delivery, payment and orders",
        "greeting": ("Assalomu alaykum! Mahsulotlar yoki buyurtma bo'yicha savolingizni yozing.",
                     "Здравствуйте! Напишите ваш вопрос о товарах или заказе.",
                     "Hello! Write your question about products or an order."),
    },
    "clinic": {
        "title": ("Klinika", "Клиника", "Clinic"),
        "template": "4",
        "kind": "a clinic: medical services, doctor appointments and working hours",
        "greeting": ("Assalomu alaykum! Qabulga yozilish yoki xizmatlar haqida savolingizni yozing.",
                     "Здравствуйте! Напишите, что вас интересует: запись на приём или услуги.",
                     "Hello! Write your question about services or booking an appointment."),
    },
    "salon": {
        "title": ("Go'zallik salon", "Салон красоты", "Beauty salon"),
        "template": "2",
        "kind": "a beauty salon or barbershop: services, prices and booking a time",
        "greeting": ("Assalomu alaykum! Xizmatlar yoki yozilish bo'yicha savolingizni yozing.",
                     "Здравствуйте! Напишите, что вас интересует: услуги или запись.",
                     "Hello! Write your question about services or booking."),
    },
    "other": {
        "title": ("Boshqa", "Другое", "Other"),
        "template": None,
        "kind": "a small business",
        "greeting": ("Assalomu alaykum! Savolingizni yozing, tez javob beramiz.",
                     "Здравствуйте! Напишите ваш вопрос, ответим быстро.",
                     "Hello! Write your question and we will reply quickly."),
    },
}
KEYS = tuple(PROFILES)
_INDEX = {"uz": 0, "ru": 1, "en": 2}


def title(key: str, lang: str) -> str:
    return PROFILES[key]["title"][_INDEX.get(lang, 2)]


def kind_of(owner, group=None) -> str:
    """The business context for the AI: the group's profile if it has one, else the owner's, else nothing."""
    key = (getattr(group, "profile", "") or "") or (getattr(owner, "profile", "") or "")
    profile = PROFILES.get(key)
    return profile["kind"] if profile else ""


def apply(owner, key: str) -> bool:
    """Choose a profile. The matching template fills the knowledge base only while it is empty."""
    if key not in PROFILES:
        return False
    owner.profile = key
    template = PROFILES[key]["template"]
    if template and not owner.info.strip():
        owner.info = TEMPLATES[template][1]
    return True


def greeting(owner) -> str:
    profile = PROFILES.get(owner.profile)
    if not profile:
        return ""
    return profile["greeting"][_INDEX.get(owner.greet_lang, 0)]


# Buttons that come first on the main keyboard for each profile (the rest keep their usual order).
FEATURED = {
    "education": ("questions", "faq", "info"),  # questions from students, ready answers, courses info
    "shop": ("questions", "quick", "faq"),      # quick replies for price and delivery questions
    "clinic": ("questions", "faq", "hours"),    # visits, hours, doctors' answers
    "salon": ("questions", "quick", "greet"),   # bookings and a welcome for new clients
    "other": (),
}


def featured(key: str) -> tuple:
    return FEATURED.get(key, ())
