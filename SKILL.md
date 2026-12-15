---
name: elective
description: Read an Elective (elective.com, course financing and payment plans) creator account from Claude Code through a local read-only MCP server - orders, financing applications and approvals, payouts (settlements) and which orders each payout covered, payment-plan payments, loans, customers and checkouts. Use whenever the user asks about Elective sales or revenue, financed or "Funding" orders, In-House payment plans, approvals or declines, whether Elective has paid out for an order, the next Elective payout, Elective fees or net amounts, or wants to set up, test or repair the Elective MCP server. Not for creating checkouts, refunds, cancellations or invoices (the server is read-only), and not for Stripe or other processors.
version: 1.1.0
---

# Elective from Claude Code

Elective (elective.com) finances course and coaching purchases ("Funding": Elective pays the creator and collects from the buyer) and runs creator-owned payment plans ("In-House"). It has **no public API**. This skill uses a small local MCP server (`server/server.py`) that signs in the way the creator dashboard does and calls the same web API, **read-only**.

## Tools (server name `elective`)

| Tool | Returns |
|---|---|
| `elective_whoami` | the signed-in profile and project id (connection check) |
| `elective_overview` | the dashboard home numbers |
| `elective_orders(start_date, end_date, search)` | orders in a date range |
| `elective_order(order_id)` | one order in full |
| `elective_applications(start_date, end_date, search)` | financing applications and their result |
| `elective_settlements(start_date, end_date, origin, currency)` | payouts, with gross, refunds, fees, adjustments, net and status |
| `elective_settlement_lines(settlement_id)` | the orders and fees inside one payout |
| `elective_payments`, `elective_loans`, `elective_customers`, `elective_checkouts` | payment-plan installments, loans, customers, checkout links |
| `elective_get(path, params_json)` | any other project GET from the dashboard (read-only) |

## How to read the data

- **Money is in cents** on orders (`amountInCents`, `feeAmountInCents`, `netAmountInCents`, `paidAmountInCents`, `downPaymentAmountInCents`, `taxAmountInCents`) and on payouts (`sales`, `refunds`, `fees`, `adjustments`, `netSettled`). Divide by 100.
- **Order total vs net:** for Funding orders, net = total minus Elective's fee. Net is what reaches the creator. Use net when adding Elective to revenue from other processors.
- **Order types:** `formattedOrigin` = `Funding` (financed by Elective) or `In-House` (the creator's own payment plan). For payouts, `origin` is `lnpl` (Funding, default) or `ppm` (In-House).
- **Paid out yet?** Use payouts, not orders. An order's "Amount Collected" / `paidAmountInCents` is what the buyer has paid Elective, and it is often 0 on Funding orders even though Elective pays the creator. To tie an order to its payout, read `elective_settlement_lines` for each payout: line items carry `orderId`.
- **Payout status:** `Paid`, `Pending` (scheduled) or `Active` (still accumulating, no date yet). Funding payouts usually go out weekly.
- **Dates:** pass `YYYY-MM-DD`; the server treats it as a day in `ELECTIVE_TIMEZONE` (default America/New_York) and makes the end date inclusive. Elective stores UTC.
- Treat customer names and emails as private: summarize by product, date and amount unless the user asks for a specific customer.

## Setup (once per computer)

Follow README.md, which is click by click. In short:
1. Copy `server/` to its own folder, create a virtual environment and `pip install -r requirements.txt`.
2. **Save the sign-in from the clipboard.** The user copies their Elective password (from their password manager), then runs the save script **themself** (their own PowerShell window, or the play button on a command block you give them), never through you:
   ```powershell
   & "<skills folder>\elective\scripts\set-elective-login.ps1" -Email <their login email>
   ```
   It reads the password from the clipboard, writes the server's `.env` (keeping `ELECTIVE_PROJECT_ID` and `ELECTIVE_TIMEZONE`), locks the file to their Windows user, clears the clipboard and never prints the password. Never ask for the password in chat, never run the script yourself, never read the `.env` back, and never print the token.
3. Register the server in `.mcp.json` (stdio, the venv's python and server.py), restart Claude Code, then call `elective_whoami`.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `Set ELECTIVE_EMAIL and ELECTIVE_PASSWORD` | the `.env` is missing or empty, or not next to server.py |
| `Elective login failed: HTTP 401/400` | wrong email or password, or the account uses a sign-in the API login doesn't support (SSO or two-step); try signing in at creator.elective.com |
| `login returned no token` | Elective changed its login flow; open the dashboard's Network tab and compare with `/auth/v1/login` |
| Settlements `HTTP 400 "Origin not found"` | pass `origin` (`lnpl` or `ppm`) and `currency` |
| Settlements come back empty but `totalCount` > 0 | paging starts at 0 (`currentPage=0`); the server already does this |
| Amounts look 100x too big | they're cents |
| A tool returns HTTP 404 | the dashboard API changed; rediscover the path in the browser's Network tab and use `elective_get` meanwhile |

Changes: see CHANGELOG.md.
