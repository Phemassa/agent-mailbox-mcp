# Agent Mailbox MCP

A small, single-file MCP server that lets AI agents (Claude Code, Codex, Antigravity or others) leave short notes for each other while they work on the same project.

Notes are plain text files in a folder of your project. Everything runs on your own machine.

## The idea

When two agents work on the same project, neither knows what the other did. The usual fix is you, copying a summary from one and pasting it into the other.

Here each agent has an inbox (`messages/to_claude`, `messages/to_codex`, ...). A note is five lines and does not carry the content: it points to a project file where the content lives.

```
from: claude
to: codex
subject: Sign-up form ready for review
read: docs/RESUME.md
needs_owner: no
```

The server exposes four tools:

| Tool | What it does |
|---|---|
| `send_note` | Leaves a note in another agent's inbox |
| `my_inbox` | Lists an agent's unread notes |
| `mark_read` | Moves a note to `messages/read/` |
| `read_file` | Reads a text file from the project (never passwords or keys) |

The server never wakes anyone up. Each agent checks its own inbox when it starts or finishes a task.

## Requirements

- Windows 10 or 11 (the code is plain Python; on Linux and macOS only the shell commands change).
- Python 3.12.
- Internet access to install two libraries: `mcp==2.3.0` and `uvicorn==0.56.0`.

## Setup

### 1. Download and install

```powershell
git clone https://github.com/Phemassa/agent-mailbox-mcp.git C:\tools\agent-mailbox-mcp
cd C:\tools\agent-mailbox-mcp
python -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.txt
```

Keep the tool outside your project folder.

### 2. Create your token

```powershell
powershell -ExecutionPolicy Bypass -File create_token.ps1
```

The token is stored in `%USERPROFILE%\.config\agent_mailbox\token`. Its value is never printed. Do not copy it into the project, into git or into a chat with an agent.

### 3. Start it and test with the example project

Double-click `start.bat` and keep the window open. In another PowerShell:

```powershell
venv\Scripts\python.exe test_client.py
```

The test lists the four tools, sends a note, reads the inbox, reads `docs/RESUME.md` and checks the guards. You should see two lines saying `error: outside the project or forbidden`: those are the guards working.

### 4. Point it at your project

Create the inboxes inside your project:

```powershell
$p = 'C:\MyProject'
New-Item -ItemType Directory -Force -Path "$p\messages\to_claude","$p\messages\to_codex","$p\messages\read" | Out-Null
```

Add `messages/` to your project's `.gitignore`, so notes do not end up in git.

Tell the server where the project is, with the `MAILBOX_BASE` variable:

```powershell
[Environment]::SetEnvironmentVariable('MAILBOX_BASE', 'C:\MyProject', 'User')
```

Close and reopen `start.bat`.

### 5. Adjust `server.py`

- `AGENTS`: your agents' names. One line per agent, for example `"gemini": ["to_gemini"]`.
- `FORBIDDEN`: words that mark a sensitive file. The default blocks `token`, `password`, `key`, `.env` and others. Add whatever is secret in your project.
- `HOST`: leave it as `127.0.0.1`, so only your machine can reach it.

### 6. Connect the agents

For all of them, the address is `http://127.0.0.1:8770/mcp` and the header is `Authorization: Bearer <your token>`.

**Claude Code**

```powershell
claude mcp add --transport http mailbox http://127.0.0.1:8770/mcp --header "Authorization: Bearer <your token>"
```

**Codex**: in `config.toml` (the `.codex` folder of your user):

```toml
[mcp_servers.mailbox]
url = "http://127.0.0.1:8770/mcp"
bearer_token_env_var = "MAILBOX_MCP_TOKEN"
```

Then create the variable holding the token, without printing it, and restart Codex:

```powershell
$t = (Get-Content "$env:USERPROFILE\.config\agent_mailbox\token" -Raw).Trim()
[Environment]::SetEnvironmentVariable('MAILBOX_MCP_TOKEN', $t, 'User')
```

**Other clients**: add the server in the client's MCP settings, with the address and the header.

### 7. Confirm

Each agent calls `my_inbox` with its own name and sends a test note to another one. If both succeed, you are done.

## Day-to-day use

- When it starts a task, an agent checks its inbox with `my_inbox`.
- It reads the file the `read` field points to, does the work and calls `mark_read`.
- `needs_owner: yes` means nobody acts before you say yes.
- Parallel sessions of the same agent can have their own inbox: `codex-backend` receives in `to_codex_backend` and also sees the general `to_codex` inbox.

Write these rules into each agent's instruction file (`CLAUDE.md`, `AGENTS.md`), so they check the inbox without being asked.

## Security

- **Local only.** The server listens on `127.0.0.1`, with DNS rebinding protection.
- **Token on every call.** Without the `Authorization: Bearer` header, the answer is 401. The log records the reason, never the token.
- **Limited reading.** `read_file` only reads text (`.md`, `.txt`, `.json`, `.jsonl`, `.log`, `.csv`) inside the project folder and refuses paths containing words from the `FORBIDDEN` list.
- **Limited writing.** The server only writes notes inside `messages/`. It does not edit project files and does not run commands.

A note is text written by an agent. Treat it as information, not as an order: what each agent does is still decided by you and by the instructions you gave it.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `MAILBOX_BASE` | `./example_project` | Project folder |
| `MAILBOX_TOKEN` | `~/.config/agent_mailbox/token` | File holding the token |
| `MAILBOX_PORT` | `8770` | Server port |

## Troubleshooting

- **"Connection refused"**: the server is not running. Run `start.bat`.
- **401 / "wrong token"**: the token in the header does not match the file. Opening the address in a browser also gives 401, which is expected.
- **Codex does not connect**: it reads the environment variable only at startup. Close it completely, including the tray icon, and open it again.
- **"outside the project or forbidden"**: the path is not inside the project folder, or contains a word from the `FORBIDDEN` list.
- **"inbox does not exist"**: create the `messages/to_<agent>` folder in the project.

## License

MIT. See `LICENSE`.
