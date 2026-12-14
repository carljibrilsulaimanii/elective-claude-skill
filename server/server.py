"""
server.py - Elective MCP server (read-only)
Author:  carljibrilsulaimanii (with Claude Code)
Date:    2026-12-14 (v1.0.0)
Lives:   in its own folder with a .venv and a .env, registered in Claude Code as the "elective" MCP server
         (see the elective skill's README).
What:    Lets Claude read an Elective (elective.com) creator account: orders, order details, applications
         (approvals), settlements (payouts) and their line items, payment-plan payments, loans, customers,
         checkouts and the project overview. It signs in the same way creator.elective.com does
         (POST /auth/v1/login with email and password, then a Bearer token on every call) and signs in again
         when the token expires.
Why:     Elective has no public API. Revenue, financing and payout questions need live Elective numbers.
Safety:  Read-only by design. The only non-GET call is the login. Every tool is a GET under
         /projects/<project id>/ or /app/. Refunds, cancellations, invoices, checkouts and settings changes are
         not exposed. This uses the dashboard's private web API, which Elective can change without notice.
Config:  .env next to this file (never commit it):
           ELECTIVE_EMAIL=...        the Elective login email
           ELECTIVE_PASSWORD=...     its password (stays on this computer; only ever sent to Elective)
           ELECTIVE_PROJECT_ID=...   optional; defaults to the account's default project
           ELECTIVE_TIMEZONE=...     optional; the time zone for YYYY-MM-DD dates (default America/New_York)
"""
import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from mcp.server.mcpserver import MCPServer

HERE = Path(__file__).resolve().parent
BASE = "https://api.elective.com/api/creators"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36")


def load_env():
    f = HERE / ".env"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_env()
mcp = MCPServer("elective")
_state = {"token": None, "at": 0.0, "project": os.environ.get("ELECTIVE_PROJECT_ID") or None}
session = requests.Session()
session.headers.update({"User-Agent": UA, "Accept": "application/json", "Origin": "https://creator.elective.com",
                        "Referer": "https://creator.elective.com/"})


def _login():
    email, pw = os.environ.get("ELECTIVE_EMAIL"), os.environ.get("ELECTIVE_PASSWORD")
    if not email or not pw:
        raise RuntimeError("Set ELECTIVE_EMAIL and ELECTIVE_PASSWORD in " + str(HERE / ".env"))
    r = session.post(BASE + "/auth/v1/login", json={"email": email, "password": pw}, timeout=60)
    if r.status_code != 200:
        raise RuntimeError(f"Elective login failed: HTTP {r.status_code} {r.text[:200]}")
    tok = (r.json() or {}).get("token")
    if not tok:
        raise RuntimeError("Elective login returned no token (two-step sign-in or a changed login flow?)")
    _state["token"], _state["at"] = tok, time.time()


def _get(path, params=None, raw=False):
    """GET BASE+path with the session token; signs in again once on 401/403."""
    for attempt in range(2):
        if not _state["token"]:
            _login()
        r = session.get(BASE + path, params={k: v for k, v in (params or {}).items() if v is not None},
                        headers={"Authorization": "Bearer " + _state["token"]}, timeout=90)
        if r.status_code in (401, 403) and attempt == 0:
            _state["token"] = None
            continue
        if r.status_code >= 400:
            raise RuntimeError(f"Elective GET {path}: HTTP {r.status_code} {r.text[:300]}")
        if raw:
            return r.text
        try:
            return r.json()
        except ValueError:
            return r.text
    raise RuntimeError("Elective sign-in did not stick")


def _project():
    if not _state["project"]:
        d = _get("/default-project")
        pid = None
        if isinstance(d, dict):
            pid = d.get("projectId") or d.get("id") or (d.get("project") or {}).get("id")
        if not pid:
            raise RuntimeError("Couldn't find the default project; set ELECTIVE_PROJECT_ID in .env. Got: " + json.dumps(d)[:300])
        _state["project"] = pid
    return _state["project"]


def _iso(d, end=False):
    """Accept YYYY-MM-DD (a day in ELECTIVE_TIMEZONE, default America/New_York) or a full ISO time; return UTC
    ISO for Elective's date filters. An end date covers the whole day."""
    if not d:
        return None
    if len(d) == 10:
        tz = ZoneInfo(os.environ.get("ELECTIVE_TIMEZONE") or "America/New_York")
        dt = datetime.strptime(d, "%Y-%m-%d") + (timedelta(days=1) if end else timedelta(0))
        return dt.replace(tzinfo=tz).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    return d


def _paged(path, params, page_size, max_pages):
    """Follow Elective's pageSize/offset paging and return all rows plus the last response's other keys."""
    rows, offset, last = [], 0, {}
    for _ in range(max_pages):
        p = dict(params, pageSize=page_size, offset=offset)
        d = _get(path, p)
        if not isinstance(d, dict):
            return {"rows": d}
        batch = None
        for k in ("data", "orders", "items", "results", "rows", "applications", "settlements", "payments", "loans", "students"):
            if isinstance(d.get(k), list):
                batch = d[k]
                break
        if batch is None:
            return d
        rows += batch
        last = {k: v for k, v in d.items() if not isinstance(v, list)}
        if len(batch) < page_size:
            break
        offset += page_size
    return {"count": len(rows), "rows": rows, **{"meta": last}}


@mcp.tool()
def elective_whoami() -> dict:
    """Check the Elective connection: the signed-in user's profile and the project being read."""
    prof = _get("/app/v1/user_profile")
    return {"project_id": _project(), "profile": prof}


@mcp.tool()
def elective_overview() -> dict:
    """The project's overview numbers, as on the Elective dashboard home."""
    return _get(f"/projects/{_project()}/overview")


@mcp.tool()
def elective_orders(start_date: str, end_date: str, search: str = "", page_size: int = 100, max_pages: int = 20) -> dict:
    """Orders between two dates (YYYY-MM-DD days in ELECTIVE_TIMEZONE, end date included, or full ISO times).
    Each order has completedAt, checkoutName, formattedOrigin (Funding = financed by Elective, In-House = payment
    plan), installmentsCount, status, and money in CENTS: amountInCents (order total), feeAmountInCents,
    netAmountInCents, paidAmountInCents, downPaymentAmountInCents, taxAmountInCents. `search` filters by customer
    name or email, as in the dashboard."""
    return _paged(f"/projects/{_project()}/orders",
                  {"startDate": _iso(start_date), "endDate": _iso(end_date, end=True), "search": search},
                  page_size, max_pages)


@mcp.tool()
def elective_order(order_id: str) -> dict:
    """One order in full, by its Elective order id."""
    return _get(f"/projects/{_project()}/orders/{order_id}")


@mcp.tool()
def elective_applications(start_date: str = "", end_date: str = "", search: str = "", page_size: int = 100, max_pages: int = 20) -> dict:
    """Financing applications (approvals): created/expires dates, product, type and result.
    Dates are YYYY-MM-DD days in ELECTIVE_TIMEZONE (end included) or full ISO times; leave both blank for the dashboard default."""
    return _paged(f"/projects/{_project()}/applications",
                  {"startDate": _iso(start_date), "endDate": _iso(end_date, end=True), "search": search},
                  page_size, max_pages)


@mcp.tool()
def elective_settlements(start_date: str = "", end_date: str = "", origin: str = "lnpl", currency: str = "USD",
                         page_size: int = 50, max_pages: int = 20) -> dict:
    """Settlements: the payouts Elective has sent (or is building) to you, with period, payout date, gross,
    refunds, adjustments, fees, netSettled (the payout) and status ("Active" = still accumulating).
    origin: "lnpl" = Funding (financed by Elective, the default) or "ppm" = In-House payment plans.
    Dates are YYYY-MM-DD days in ELECTIVE_TIMEZONE (end included). Use elective_settlement_lines for the orders in a payout."""
    rows, page, last = [], 0, {}  # Elective's currentPage starts at 0
    for _ in range(max_pages):
        d = _get(f"/projects/{_project()}/settlements",
                 {"startDate": _iso(start_date), "endDate": _iso(end_date, end=True), "pageSize": page_size,
                  "currentPage": page, "origin": origin, "currency": currency})
        batch = d.get("payouts", []) if isinstance(d, dict) else []
        rows += batch
        last = {k: v for k, v in d.items() if k != "payouts"} if isinstance(d, dict) else {}
        if len(batch) < page_size:
            break
        page += 1
    return {"count": len(rows), "payouts": rows, "meta": last}


@mcp.tool()
def elective_settlement_lines(settlement_id: str, origin: str = "lnpl", currency: str = "USD") -> dict:
    """One settlement (payout) and its line items: which orders, fees and amounts it paid out."""
    pid, p = _project(), {"origin": origin, "currency": currency}
    return {"settlement": _get(f"/projects/{pid}/settlements/{settlement_id}", p),
            "line_items": _get(f"/projects/{pid}/settlements/{settlement_id}/line-items", p)}


@mcp.tool()
def elective_payments(start_date: str = "", end_date: str = "", search: str = "", page_size: int = 100, max_pages: int = 20) -> dict:
    """Payment-plan payments (Elective 'Payments' page): installments customers paid or missed."""
    return _paged(f"/projects/{_project()}/ppm/payments",
                  {"startDate": _iso(start_date), "endDate": _iso(end_date, end=True), "search": search},
                  page_size, max_pages)


@mcp.tool()
def elective_loans(search: str = "", page_size: int = 100, max_pages: int = 20) -> dict:
    """Financed loans and their status (current, late, disputed)."""
    return _paged(f"/projects/{_project()}/loans", {"search": search}, page_size, max_pages)


@mcp.tool()
def elective_customers(search: str = "", page_size: int = 100, max_pages: int = 20) -> dict:
    """Customers (Elective calls them students)."""
    return _paged(f"/projects/{_project()}/students", {"search": search}, page_size, max_pages)


@mcp.tool()
def elective_checkouts() -> dict:
    """The project's checkout links and products."""
    return _get(f"/projects/{_project()}/checkouts")


@mcp.tool()
def elective_get(path: str, params_json: str = "{}") -> dict:
    """Read-only escape hatch for other dashboard GET calls, for example 'disputes' or 'invoices'.
    `path` is relative to the project, like 'invoices' or 'orders/<id>/refund-data'. GET only."""
    path = path.strip().lstrip("/")
    if path.startswith(("auth", "app/", "invite", "onboarding")) or ".." in path:
        raise RuntimeError("Only project paths are allowed here")
    return _get(f"/projects/{_project()}/{path}", json.loads(params_json or "{}"))


if __name__ == "__main__":
    mcp.run()
