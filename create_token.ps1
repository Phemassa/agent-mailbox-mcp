# Creates the Agent Mailbox MCP token outside the project, without printing its value.
# Usage: powershell -ExecutionPolicy Bypass -File create_token.ps1
$file = if ($env:MAILBOX_TOKEN) { $env:MAILBOX_TOKEN } else { Join-Path $env:USERPROFILE '.config\agent_mailbox\token' }
if (Test-Path $file) {
    Write-Host "A token already exists at $file. Delete the file if you want a new one."
    exit 0
}
New-Item -ItemType Directory -Force -Path (Split-Path $file) | Out-Null
$b = New-Object byte[] 32
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$rng.GetBytes($b); $rng.Dispose()
$t = [Convert]::ToBase64String($b).TrimEnd('=').Replace('+', '-').Replace('/', '_')
[IO.File]::WriteAllText($file, $t, (New-Object System.Text.UTF8Encoding($false)))
Write-Host "Token created at $file (the value is not shown)."
