# Contributing

Small pull requests that address one item in the README roadmap are welcome. Describe the concrete trigger, before/after behavior and validation.

```sh
python -m unittest discover -s tests -v
python scripts/check_public.py
```

Tests must be offline and use synthetic data. A green unit test does not establish live payment support. When reporting a live observation, include its date, endpoint template, method and sanitized result. Distinguish successful authentication, preparation, OTP acceptance and order creation.

Use your own authorized account. Do not attach HAR files, screenshots of account/payment screens, raw JSON responses, tokens, cookies, OTPs, card identifiers or addresses. Replace dynamic URL segments with placeholders. Preserve retry guards, same-account checks and cart ownership checks.

The current working implementation uses only Python's standard library. Document new dependencies and platform requirements if changing that.

For imported or adapted code, identify its source revision and license, retain its copyright/license notices, and update THIRD_PARTY_NOTICES.md. Do not replace third-party copyright holders with this project's contributors. A public repository or an absent LICENSE file is not enough evidence to assign MIT to its contents.
