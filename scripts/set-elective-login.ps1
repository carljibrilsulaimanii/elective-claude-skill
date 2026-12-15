<#
  set-elective-login.ps1 -- elective skill
  Author:  carljibrilsulaimanii (with Claude Code)
  Date:    2026-12-15
  Lives:   <skills folder>\elective\scripts\set-elective-login.ps1
  What:    Saves your Elective sign-in into the Elective MCP server's settings file
           (%USERPROFILE%\elective-mcp\.env by default). The email comes from -Email (or a prompt);
           the password is read straight from the clipboard, then the clipboard is cleared. The
           file is locked so only your Windows user can read it. Existing ELECTIVE_PROJECT_ID and
           ELECTIVE_TIMEZONE values are kept.
  Why:     So the password goes from your password manager to your computer without being typed
           or pasted into a chat, shown on screen or written to a log. It never prints the password.

  How to use:
    1. Copy your Elective password (from your password manager, with its copy button).
    2. Run this yourself, in your own PowerShell window or with the play button on the command
       block Claude gives you (not through Claude):
           & "<skills folder>\elective\scripts\set-elective-login.ps1" -Email you@yourcompany.com
    3. Quit Claude fully and reopen it, then ask Claude to check the Elective connection.
#>

param(
    [string]$Email,
    [string]$Folder = (Join-Path $env:USERPROFILE 'elective-mcp')
)

$ErrorActionPreference = 'Stop'

if (-not (Test-Path (Join-Path $Folder 'server.py'))) {
    Write-Host "Couldn't find the Elective server in $Folder. Ask Claude to finish installing it first, or pass -Folder." -ForegroundColor Yellow
    exit 1
}
foreach ($bad in @('OneDrive', 'Dropbox', 'Google Drive', 'iCloud')) {
    if ($Folder -like "*$bad*") {
        Write-Host "Stopped: $Folder is inside $bad. The sign-in must not live in a synced folder." -ForegroundColor Red
        exit 1
    }
}

if ([string]::IsNullOrWhiteSpace($Email)) { $Email = Read-Host "Your Elective login email" }
$Email = $Email.Trim()
if ($Email -notmatch '^[^@\s]+@[^@\s]+\.[^@\s]+$') {
    Write-Host "That doesn't look like an email address. No change made." -ForegroundColor Yellow
    exit 1
}

$pw = Get-Clipboard -Raw
if ($pw) { $pw = $pw.TrimEnd("`r", "`n") }
if ([string]::IsNullOrEmpty($pw)) {
    Write-Host "Your clipboard is empty. Copy your Elective password first, then run this again." -ForegroundColor Yellow
    exit 1
}
if ($pw -match "[`r`n]") {
    Write-Host "The clipboard holds more than one line, so it isn't just the password. Copy it again, then rerun." -ForegroundColor Yellow
    $pw = $null
    exit 1
}
if ($pw -eq $Email) {
    Write-Host "The clipboard holds your email, not your password. Copy the password, then rerun." -ForegroundColor Yellow
    $pw = $null
    exit 1
}

# Keep the optional settings that are already there.
$envPath = Join-Path $Folder '.env'
$project = ''
$tz = 'America/New_York'
if (Test-Path $envPath) {
    foreach ($line in Get-Content $envPath) {
        if ($line -match '^\s*ELECTIVE_PROJECT_ID\s*=\s*(.*)$') { $project = $Matches[1].Trim() }
        if ($line -match '^\s*ELECTIVE_TIMEZONE\s*=\s*(.*)$' -and $Matches[1].Trim()) { $tz = $Matches[1].Trim() }
    }
}

$text = "# Elective MCP sign-in. Never commit or share this file.`n" +
        "ELECTIVE_EMAIL=$Email`nELECTIVE_PASSWORD=$pw`nELECTIVE_PROJECT_ID=$project`nELECTIVE_TIMEZONE=$tz`n"
[IO.File]::WriteAllText($envPath, $text, (New-Object Text.UTF8Encoding($false)))
$pw = $null
$text = $null
[GC]::Collect()

$me = [Security.Principal.WindowsIdentity]::GetCurrent().Name
icacls $envPath /inheritance:r /grant:r "${me}:(R,W)" | Out-Null

# Empty the clipboard so the password doesn't sit there.
cmd /c "echo off | clip"

Write-Host "Saved your Elective sign-in to $envPath (only $me can read it)." -ForegroundColor Green
Write-Host "Your clipboard has been cleared. If Windows clipboard history is on (Win+V), delete the password from it there too."
Write-Host ""
Write-Host "Next: quit Claude fully (File, Exit) and reopen it, then ask Claude: Check the Elective connection."
