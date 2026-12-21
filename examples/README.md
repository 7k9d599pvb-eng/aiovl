# Example bot

Install the SDK from the repository root with `python -m pip install .`, then
run `python examples/echo.py`. The example reads `VLOOK_BOT_TOKEN` from protected
process configuration or prompts with hidden input. Never put a real token in
source files or command arguments. `Bot(token)` uses `https://api.vlookme.com`.

`echo.py` demonstrates `/start` and `/help` aliases, `/echo` and `/say` arguments,
inline and reply keyboard builders, known and unknown callback answers, stable
request IDs, token-only startup and acknowledged polling with bounded transport
retries. Commands precede the catch-all text handler. It runs in your Python
process; VLook does not execute this file for you.

Cloud bot messages are available to the VLook service and your bot process;
they do not use human-chat Matrix E2EE. No account credentials are needed.
The router is exercised offline by `tests/test_aiovl_example.py`; actually
running this example requires a valid bot token and HTTPS connectivity.
