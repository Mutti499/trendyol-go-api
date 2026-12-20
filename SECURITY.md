# Sensitive data

This repository distributes code and synthetic fixtures only. Runtime sessions, device context, cards, addresses, payment results and transaction ledgers belong under ignored `private/`. DPAPI encryption does not make a file suitable for public publication.

Do not post credentials or a live callback URL in an issue. Report a code-level problem using synthetic data. For a vulnerability that cannot be described without exposing secrets, use GitHub private vulnerability reporting if enabled; otherwise ask for a private reporting channel without including sensitive details.

`scripts/check_public.py` detects several common leaks and forbidden runtime files. It is a limited check, not a guarantee that arbitrary content is anonymous. Review the exact staged diff and release file list before publishing.
