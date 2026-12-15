# Elective skill + MCP server for Claude Code

A Claude Code skill and a small **read-only** MCP server for [Elective](https://elective.com) creator accounts. Elective finances course and coaching purchases and runs payment plans, but has no public API. The server signs in the same way the creator dashboard does and reads the same data, so Claude can answer questions like:

- "What Elective orders came in this week, and what's our net after fees?"
- "Has Elective paid out for the orders from Dec 1-13? When's the next payout?"
- "How many financing applications were approved or declined this month, and for which product?"

The server only reads. It can't create checkouts, refund, cancel or invoice.

> It uses Elective's private dashboard API, which Elective can change at any time. Use it for your own account only.

## What's in the repo

- `SKILL.md`: the instructions Claude follows (tools, how to read the data, troubleshooting)
- `server/server.py`: the MCP server
- `server/requirements.txt`: Python packages
- `server/.env.example`: the settings file to copy
- `scripts/set-elective-login.ps1`: saves your sign-in into `.env` from the clipboard
- `CHANGELOG.md`: version history

## Install (Windows, click by click)

You need Python 3.11+ and Claude Code.

1. **Get the files.** In PowerShell:
   ```powershell
   git clone https://github.com/carljibrilsulaimanii/elective-claude-skill "$env:USERPROFILE\.claude\skills\elective"
   ```
2. **Make a folder for the server and copy it there:**
   ```powershell
   $srv = "$env:USERPROFILE\elective-mcp"
   New-Item -ItemType Directory -Force $srv | Out-Null
   Copy-Item "$env:USERPROFILE\.claude\skills\elective\server\*" $srv
   Copy-Item "$env:USERPROFILE\.claude\skills\elective\server\.env.example" "$srv\.env"
   ```
3. **Install the Python packages:**
   ```powershell
   python -m venv "$srv\.venv"
   & "$srv\.venv\Scripts\python.exe" -m pip install -r "$srv\requirements.txt"
   ```
4. **Add your sign-in from the clipboard.** Copy your Elective password (from your password manager, with its copy button). Don't paste it anywhere. Then run, with your own login email:
   ```powershell
   & "$env:USERPROFILE\.claude\skills\elective\scripts\set-elective-login.ps1" -Email you@yourcompany.com
   ```
   The script reads the password from your clipboard, saves it with your email in `%USERPROFILE%\elective-mcp\.env`, locks the file so only your Windows user can read it, clears the clipboard and never shows the password. If Windows clipboard history (Win+V) is on, delete the password from it there too. Don't share or commit the `.env`.
5. **Register the server.** Add this to your project's `.mcp.json` (or `%USERPROFILE%\.claude.json` under `mcpServers` for all projects), replacing `YOU` with your Windows user name:
   ```json
   {
     "mcpServers": {
       "elective": {
         "type": "stdio",
         "command": "C:\\Users\\YOU\\elective-mcp\\.venv\\Scripts\\python.exe",
         "args": ["C:\\Users\\YOU\\elective-mcp\\server.py"]
       }
     }
   }
   ```
   With the Claude Code CLI you can instead run:
   ```powershell
   claude mcp add -s user elective -- "$srv\.venv\Scripts\python.exe" "$srv\server.py"
   ```
6. **Quit Claude Code fully, reopen it,** and ask: "Check the Elective connection." Claude runs `elective_whoami`.

macOS and Linux: same steps, using `~/elective-mcp`, `python3 -m venv`, and `.venv/bin/python`.

## Settings (`.env`)

| Setting | Required | What it does |
|---|---|---|
| `ELECTIVE_EMAIL` | yes | your Elective login email |
| `ELECTIVE_PASSWORD` | yes | its password |
| `ELECTIVE_PROJECT_ID` | no | which project to read; defaults to your account's default project (it's in the dashboard URL: `creator.elective.com/projects/<id>`) |
| `ELECTIVE_TIMEZONE` | no | time zone for `YYYY-MM-DD` dates, default `America/New_York` |

## Good to know

- Amounts come back in **cents**.
- "Funding" orders are financed by Elective. Elective pays you net of its fee, and the payouts list shows when. "In-House" orders are your own payment plans.
- To see whether an order has been paid out, look at payouts and their line items, not the order's "amount collected."

## Sources

Built by reading the creator dashboard's own network calls; Elective publishes no API documentation for creators.
