"""The whole chat conversation, with real services and fake AI providers."""
import asyncio
import json

from app.ai.image_providers import ImageResult, OpenAICompatImageProvider
from app.ai.providers import ProviderError
from app.ai.search_providers import VideoResult
from app.ai.service import AIService
from app.bot.dialog import Dialog
from app.bot.texts import MENU, t
from app.config import Settings, load_dotenv
from app.container import build_services
from app.security.telegram_auth import TelegramUser
from tests.test_ai import Scripted, ideas_json

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


class Images:
    name = "fake"

    def __init__(self, fail=False):
        self.fail = fail

    async def generate(self, prompt, aspect_ratio):
        if self.fail:
            raise ProviderError("down")
        return ImageResult(PNG)


class Videos:
    name = "fake"

    async def search(self, query, max_results):
        return [VideoResult("Clip", "YouTube", "Ch", "https://www.youtube.com/watch?v=1", None, 65, "")]


def make(tmp_path, replies=(), image=None, persist=True):
    settings = Settings(telegram_bot_token="1:x", data_file=str(tmp_path / "s.json"))
    services = build_services(settings, ai=AIService([Scripted("p", list(replies))]), persist=persist)
    services.images._provider, services.images._backoff = image or Images(), 0
    services.videos._provider = Videos()
    return Dialog(services, settings), services


async def user_of(services):
    return await services.users.upsert_from_telegram(TelegramUser(id=7, first_name="Ali", language_code="uz"))


async def collect(generator):
    return [reply async for reply in generator]


async def used(services, user, feature):
    return (await services.usage.snapshot(user.id))["features"][feature]["used"]


def test_start_shows_menu_and_needs_no_mini_app(tmp_path):
    async def go():
        dialog, services = make(tmp_path)
        [reply] = await collect(dialog.on_text(await user_of(services), "/start"))
        assert reply.menu and "Ali" in reply.text and "MINI_APP" not in reply.text

    asyncio.run(go())


def test_ideas_then_history_then_delete(tmp_path):
    async def go():
        dialog, services = make(tmp_path, [ideas_json(5)])
        user = await user_of(services)
        [menu] = await collect(dialog.on_text(user, MENU["uz"]["ideas"]))
        assert ("Sayohat", "cat:travel") in [b for row in menu.buttons for b in row]
        await collect(dialog.on_button(user, "cat:travel"))
        out = await collect(dialog.on_text(user, "Samarqand"))
        assert len(out) == 7 and "Idea 0" in out[1].text  # progress, 5 ideas, done
        [history] = await collect(dialog.on_text(user, "/history"))
        data = history.buttons[0][0][1]
        [item] = await collect(dialog.on_button(user, data))
        assert "Idea 4" in item.text
        [deleted] = await collect(dialog.on_button(user, item.buttons[0][0][1]))
        assert deleted.text == t("uz", "deleted")

    asyncio.run(go())


def test_text_flow(tmp_path):
    async def go():
        reply = json.dumps({"variants": ["Bir", "Ikki"], "hashtags": ["kofe"]})
        dialog, services = make(tmp_path, [reply])
        user = await user_of(services)
        for data in ("kind:caption", "style:funny"):
            await collect(dialog.on_button(user, data))
        out = await collect(dialog.on_text(user, "Yangi qahvaxona"))
        assert [r.text for r in out[1:3]] == ["Bir\n\n#kofe", "Ikki\n\n#kofe"]
        assert await used(services, user, "text") == 1

    asyncio.run(go())


def test_image_success_and_failure_refunds(tmp_path):
    async def go():
        for provider, expected in ((Images(), PNG), (Images(fail=True), None)):
            dialog, services = make(tmp_path, image=provider, persist=False)
            user = await user_of(services)
            for data in ("img:modern", "ratio:9:16"):
                await collect(dialog.on_button(user, data))
            out = await collect(dialog.on_text(user, "tog' manzarasi"))
            assert out[-1].photo == expected
            assert await used(services, user, "image") == (1 if expected else 0)

    asyncio.run(go())


def test_video_search_and_cancel(tmp_path):
    async def go():
        dialog, services = make(tmp_path)
        user = await user_of(services)
        await collect(dialog.on_text(user, "/video"))
        out = await collect(dialog.on_text(user, "tabiat"))
        assert "watch?v=1" in out[-1].text and "1:05" in out[-1].text
        await collect(dialog.on_text(user, "/cancel"))
        [reply] = await collect(dialog.on_text(user, "tabiat"))
        assert reply.text == t("uz", "menu")

    asyncio.run(go())


def test_quota_ai_failure_and_bad_input(tmp_path):
    async def go():
        dialog, services = make(tmp_path, [ProviderError("x")])
        user = await user_of(services)
        await collect(dialog.on_button(user, "cat:food"))
        out = await collect(dialog.on_button(user, "skip:topic"))
        assert out[-1].text == t("uz", "unavailable") and await used(services, user, "ideas") == 0
        for _ in range(5):
            await services.usage.consume(user.id, "ideas")
        await collect(dialog.on_button(user, "cat:food"))
        out = await collect(dialog.on_button(user, "skip:topic"))
        assert out[-1].text == t("uz", "quota")
        await collect(dialog.on_button(user, "img:modern"))
        await collect(dialog.on_button(user, "ratio:1:1"))
        [bad] = await collect(dialog.on_text(user, "ab"))
        assert bad.text == t("uz", "bad_input")

    asyncio.run(go())


def test_data_survives_restart(tmp_path):
    async def go():
        dialog, services = make(tmp_path)
        user = await user_of(services)
        await services.users.set_language(7, "ru")
        await services.usage.consume(user.id, "text")
        await services.content.add_text(user.id, "caption", "ru", "funny", "t", "b")
        services.save()
        _, again = make(tmp_path)
        same = await again.users.get_by_telegram_id(7)
        assert same.id == user.id and same.language_code == "ru"
        assert await used(again, same, "text") == 1
        assert len(await again.content.list_texts(same.id, 5, 0)) == 1

    asyncio.run(go())


def test_dotenv_and_empty_values(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("TELEGRAM_BOT_TOKEN=1:abc   # comment\nIMAGE_COST_MICRO_USD=\n", encoding="utf-8")
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("IMAGE_COST_MICRO_USD", raising=False)
    load_dotenv(str(env))
    settings = Settings.from_env()
    assert settings.telegram_bot_token == "1:abc" and settings.image_cost_micro_usd == 0
    settings.validate_bot()


def test_gpt_image_request_has_no_response_format():
    sent = {}

    class Client:
        async def post(self, url, headers, json):
            sent.update(json)

            class R:
                status_code = 200

                def json(self):
                    return {"data": [{"b64_json": "aGk="}]}

            return R()

    provider = OpenAICompatImageProvider("o", "https://x/v1", "k", "gpt-image-2.5-flare", client=Client())
    asyncio.run(provider.generate("p", "9:16"))
    assert "response_format" not in sent and sent["size"] == "1152x2048"
