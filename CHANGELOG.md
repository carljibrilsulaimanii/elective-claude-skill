# Changelog

## 1.1.0 — 2026-12-15
- The sign-in is now saved by `scripts/set-elective-login.ps1`, which the user runs themself: the password comes straight from the clipboard, the `.env` is locked to their Windows user, the clipboard is cleared and the password is never printed.

## 1.0.0 — 2026-12-14
- First version: read-only MCP server for Elective creator accounts (orders, applications, payouts and their line items, payment-plan payments, loans, customers, checkouts, overview) and the skill that explains how to read the data (cents, Funding vs In-House, payout tie-out, dates).
