# Code provenance and scope of attribution

This is a project developed using existing open-source work and local API research. It is not presented as wholly independent, from-scratch work.

## What the available record establishes

| Area | Evidence and origin | What is not established |
| --- | --- | --- |
| Consumer food search, checkout and order endpoints | The original research discussion explicitly consulted [rersozlu/food402](https://github.com/rersozlu/food402), including its request/header structures | The exact upstream commit used at the time, or the origin of each corresponding Python line |
| Restaurant discovery and payment filters | The original research explicitly consulted [yusuf-eren/trendyol-yemek-mcp](https://github.com/yusuf-eren/trendyol-yemek-mcp) | A complete statement that no logic was translated or adapted |
| `client.py` and `discovery.py` | The public draft was copied from the locally developed Python clients, then stripped of personal defaults and supplied with account setup helpers | Creating Python files locally is not proof of independent authorship of all their logic |
| `tgo.py` | Local CLI, cart ownership/fingerprint checks, operation ledger, locking and public setup work | No blanket authorship claim is made for protocol definitions also described upstream |
| `payment.py` | Local implementation informed by authorized application request/response observations and payment-contract inspection; the recorded OTP callback attempts returned expiry errors | Successful end-to-end ordering, and a license grant over the provider's application or service |
| Tests, packaging and publication checks | Local offline work using synthetic fixtures | A passing test does not validate historical source provenance or a live purchase |
| `tracking.py` | Food402 web order detail / status-step fields were consulted; native order detail and delivery metadata were researched through authorized own-account GETs and the first-party tracking frontend's protocol | Active delivery transitions, live socket ingestion and courier travel time are not verified. Provider frontend/APK code is not distributed. See [TRACKING.md](../TRACKING.md) |

The reviewed archive contains Python source and documentation, not an upstream checkout or original TypeScript implementation. That observation describes the distributed files, not whether adapted ideas or code exist in them. The new local Git history cannot establish the full history of the earlier client.

## License evidence

- Food402's inspected `package.json` declares MIT; its inspected package version is 1.2.0.
- `trendyol-yemek-mcp`'s inspected `package.json` declares ISC; its inspected package version is 1.0.6.
- The declarations and source links are recorded in [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md). They are not substituted copyright notices.
- No historical revision-specific copyright notice is invented or replaced with this project's name.
- The root MIT license is intended for this project's original contributions. Existing third-party terms remain applicable to covered material.

## Remaining provenance work

The exact earlier upstream revisions and a line-by-line adaptation map were not retained in the available local records. This uncertainty is disclosed, not treated as a completed audit. If copied or translated source is identified, record its affected files/functions and revision, restore its complete applicable notices, and address any missing permission before claiming that material is cleared for distribution. Source acknowledgments alone do not cure missing rights.

For new contributions, record adapted code at the time of import. Do not describe a modification or translation as wholly original merely because its filename or programming language changed.
