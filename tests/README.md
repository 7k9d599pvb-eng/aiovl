# Standalone SDK tests

From the repository root, run:

```sh
python -B -m unittest discover -s tests -p "test_aiovl*.py"
```

The 10 modules cover client validation, media, token-only startup, method objects,
transport classification, ordered routing/polling, acknowledgement and retries,
keyboard builders, command aliases/arguments and the runnable example router.
All fixtures are synthetic or generated, and transports are injected or mocked;
these tests use no live accounts, external network requests or server modules.
The PNG fixture uses only the Python standard library; Pillow is not required.
Passing this suite does not establish current service availability or client UI
compatibility. These tests do not include private server integration tests.
