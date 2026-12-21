"""Run on the bot developer's server against a configured VLook test gateway.

The token-only interface requires a VLook gateway with the getMe contract.
Credentials come from the process environment; never print them or responses.
"""
import asyncio
import getpass
import os

from aiovl import Bot, Dispatcher, InlineKeyboardBuilder, ReplyKeyboardBuilder, Router


def make_router(bot):
    router = Router()

    @router.on_command("/start", "/help")
    async def welcome(update):
        keyboard = InlineKeyboardBuilder().button(text="Поздороваться", callback_data="hello")
        await bot.send_message(update["chat"], "Привет! Я бот VLook.",
                               request_id="welcome:" + update["updateId"],
                               reply_markup=keyboard.adjust(1).as_markup())

    @router.on_command("/echo", "/say", with_args=True)
    async def echo_command(update, command):
        await bot.send_message(update["chat"], command.args or "Использование: /echo текст",
                               request_id="command-echo:" + update["updateId"])

    @router.on_command("/keyboard")
    async def keyboard_command(update):
        keyboard = ReplyKeyboardBuilder().button(text="/help").button(text="/echo Привет")
        await bot.send_message(update["chat"], "Выберите команду.",
                               request_id="keyboard:" + update["updateId"],
                               reply_markup=keyboard.adjust(2).as_markup())

    @router.on_callback("hello")
    async def hello(update):
        query = update["callbackQuery"]
        # Reuse this id if the response is retried after a transport failure.
        await bot.answer_callback_query(
            query["id"], request_id="answer:" + query["id"], text="Готово")
        await bot.send_message(update["chat"], "Здравствуйте!",
                               request_id="callback-reply:" + update["updateId"])

    @router.on_callback()
    async def unknown_button(update):
        query = update["callbackQuery"]
        await bot.answer_callback_query(query["id"], request_id="unknown:" + query["id"],
                                        text="Эта кнопка больше не поддерживается.")

    @router.on_text()
    async def echo(update):
        # A retry for this event reuses its request ID, including after restart.
        await bot.send_message(update["chat"], update["text"],
                               request_id="echo:" + update["updateId"])

    return router


async def main():
    token = os.environ.get("VLOOK_BOT_TOKEN") or getpass.getpass("Bot token: ")
    bot = Bot(token)
    await Dispatcher(bot, router=make_router(bot), timeout=0, acknowledge=True,
                     retry_transport=True).run_polling()


if __name__ == "__main__":
    asyncio.run(main())
