# Repository instructions

- Start with README.md and docs/API_FLOW.md. This is experimental research, not a verified end-to-end ordering service.
- Never reuse the originating developer's historical purchase approval. Every live purchase needs the current user's concrete order and amount authorization.
- Offline tests only by default. Do not use a real payment as an automated test or CI check.
- Read operation-status before touching a cart. Preserve pending operations and products not added by this client. Never delete a ledger to bypass retry protection.
- Select the current user's saved address explicitly. Do not introduce personal defaults, coordinates, account IDs or local paths.
- Keep tokens, OTPs, cards, addresses, captures and DPAPI files out of commits, logs and issues. Store runtime data only in ignored private/.
- The OTP callback chain has been exercised with expired codes. A successful purchase still needs live verification and a matching new order. HTTP 200, a success URL or an intermediate success field alone are insufficient.
- Run python -m unittest discover -s tests -v and python scripts/check_public.py before proposing publication.
- Preserve THIRD_PARTY_NOTICES.md and docs/PROVENANCE.md. Do not claim independent authorship of all source or complete historical license clearance. Existing and future adapted code must retain applicable upstream notices.

- For order tracking use `tgo.py track` and read TRACKING.md. It returns a single GET snapshot. Preserve the distinction between food order state and courier state. Active transitions and live WebSocket ingestion remain unverified; do not make a test purchase without a current concrete purchase request. The current scope is data preparation, not panel integration.
