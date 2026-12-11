#!/usr/bin/env python3
"""Agent Mailbox MCP: short notes between AI agents working on the same project.

Notes only: reads and writes the messages/to_<agent>/ folders inside the project folder. Listens on this
machine only (127.0.0.1), with a Bearer token stored outside the project. Port 8770, path /mcp.

Configuration through environment variables (all optional):
  MAILBOX_BASE   project folder             (default: ./example_project, next to this file)
  MAILBOX_TOKEN  file holding the token     (default: ~/.config/agent_mailbox/token)
  MAILBOX_PORT   port                       (default: 8770)

Run: venv\\Scripts\\python server.py
"""
import hmac, os, pathlib, re, time

import uvicorn
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

HERE = pathlib.Path(__file__).resolve().parent
BASE = pathlib.Path(os.environ.get("MAILBOX_BASE", HERE / "example_project")).resolve()
MSG = BASE / "messages"
READ = MSG / "read"
TOKEN_F = pathlib.Path(os.environ.get("MAILBOX_TOKEN", "~/.config/agent_mailbox/token")).expanduser()
PORT = int(os.environ.get("MAILBOX_PORT", "8770"))

# the project's agents and each one's inbox (sessions named agent-suffix get their own inbox)
AGENTS = {
    "claude": ["to_claude"],
    "codex": ["to_codex"],
    "antigravity": ["to_antigravity"],
}
# only files in the note format: YYYY-MM-DD_HHMM_<from>_<subject>.md
PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}_\d{4}_[a-z0-9-]+_[a-z0-9-]+\.md$")
NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,30}$")
TEXT_OK = {".md", ".txt", ".json", ".jsonl", ".log", ".csv"}
# sensitive project files: never read by the server (add whatever is secret in your project)
FORBIDDEN = re.compile(r"(token|secret|password|passwd|key|credential|private|senha|chave|segredo|\.env)", re.I)
FIELDS = ("from", "to", "subject", "read", "needs_owner")


def _slug(s: str, n: int = 40) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", s)).strip("-")[:n] or "note"


def _line(s: str, n: int = 200) -> str:
    return re.sub(r"\s+", " ", str(s)).strip()[:n]


def _session(name: str):
    """'codex-backend' -> ('codex', 'backend'): a session of an agent. Own inbox: to_codex_backend.
    The session also sees the agent's general inbox."""
    base, _, suf = name.partition("-")
    return (base, suf) if suf and base in AGENTS else (name, "")


def _inboxes(who: str) -> list[pathlib.Path]:
    base, suf = _session(who)
    names = ([f"to_{base}_{suf}"] if suf else []) + AGENTS.get(base, [f"to_{base}"])
    return [MSG / n for n in names if (MSG / n).is_dir()]


def _fields(p: pathlib.Path) -> dict:
    d = {}
    for ln in p.read_text(encoding="utf-8", errors="replace").splitlines()[:8]:
        if ":" in ln:
            k, v = ln.split(":", 1)
            if k.strip() in FIELDS:
                d[k.strip()] = v.strip()
    return d


mcp = MCPServer(
    name="agent-mailbox",
    instructions=("Short notes between the project's agents (Claude, Codex and each one's sessions). "
                  "At the start and between tasks: my_inbox(who). Read what the 'read' field points to with read_file, "
                  "then mark_read. To tell another agent something: send_note (the content lives in the project, the "
                  "note only points to it). needs_owner=yes: nobody acts before the owner says yes."),
)


@mcp.tool()
def send_note(sender: str, to: str, subject: str, read: str, needs_owner: bool = False) -> str:
    """Leaves a short note in another agent's inbox. sender/to: claude, codex, or one of their sessions such as
    codex-backend (own inbox; the session also sees the agent's general inbox). subject: one line. read: path(s)
    relative to the project folder holding the content (e.g. docs/RESUME.md). needs_owner: true if the next step
    depends on the owner's yes."""
    if not NAME.match(sender) or not NAME.match(to):
        return "error: 'sender' and 'to' are short lowercase names (claude, codex...)"
    base, suf = _session(to)
    inbox = MSG / (f"to_{base}_{suf}" if suf else f"to_{to}")
    if suf:
        inbox.mkdir(parents=True, exist_ok=True)  # new session of a known agent: create its inbox
    if not inbox.is_dir():
        return f"error: inbox to_{to} does not exist. Inboxes: " + ", ".join(sorted(p.name[3:] for p in MSG.glob("to_*") if p.is_dir()))
    if not _line(subject) or not _line(read):
        return "error: subject and read are required"
    name = f"{time.strftime('%Y-%m-%d_%H%M', time.localtime())}_{_slug(sender, 20)}_{_slug(subject)}.md"
    target = inbox / name
    k = 2
    while target.exists():
        target = inbox / name.replace(".md", f"-{k}.md"); k += 1
    body = (f"from: {_line(sender, 40)}\nto: {_line(to, 40)}\nsubject: {_line(subject)}\nread: {_line(read, 300)}\n"
            f"needs_owner: {'yes' if needs_owner else 'no'}\n")
    tmp = target.with_suffix(".tmp~")
    tmp.write_text(body, encoding="utf-8"); tmp.replace(target)
    return f"ok: {target.relative_to(MSG).as_posix()}"


@mcp.tool()
def my_inbox(who: str, days: int = 7) -> list[dict]:
    """Lists the unread notes of an agent (claude, codex) or of a session (codex-backend...: its own inbox plus
    the agent's general one) from the last 'days' days, oldest first. Each item carries 'file' for mark_read."""
    if not NAME.match(who):
        return [{"error": "who: claude, codex or a session name"}]
    limit = time.time() - max(1, min(int(days), 60)) * 86400
    items = []
    for box in _inboxes(who):
        for p in box.iterdir():
            if p.is_file() and PATTERN.match(p.name) and p.stat().st_mtime >= limit:
                items.append({"file": f"{box.name}/{p.name}", "when": time.strftime("%Y-%m-%d %H:%M", time.localtime(p.stat().st_mtime)), **_fields(p)})
    return sorted(items, key=lambda x: x["file"].split("/", 1)[1])


@mcp.tool()
def mark_read(file: str) -> str:
    """Moves a note that has been read (e.g. 'to_claude/2026-01-15_1320_codex_new-task.md') to messages/read/."""
    m = re.fullmatch(r"(to_[a-z0-9_-]+)/([^/]+)", file.strip())
    if not m or not PATTERN.match(m[2]):
        return "error: use the 'file' value that my_inbox returned"
    p = MSG / m[1] / m[2]
    if not p.is_file():
        return "no longer in the inbox (maybe read by another session)"
    READ.mkdir(exist_ok=True)
    target = READ / m[2]
    if target.exists():
        target = READ / f"{m[1]}__{m[2]}"
    p.replace(target)
    return f"ok: read/{target.name}"


@mcp.tool()
def read_file(path: str, start: int = 1, lines: int = 200) -> str:
    """Reads a text file from the project (path relative to the project folder, e.g. docs/RESUME.md,
    docs/DECISIONS.md). Text only; never passwords or keys. Reads 'lines' lines from 'start' (400 at most per call)."""
    target = (BASE / path.strip().lstrip("/")).resolve()
    if BASE not in target.parents or FORBIDDEN.search(str(target.relative_to(BASE))):
        return "error: outside the project or forbidden"
    if not target.is_file():
        return "error: file does not exist"
    if target.suffix.lower() not in TEXT_OK:
        return "error: text files only (" + ", ".join(sorted(TEXT_OK)) + ")"
    start = max(1, int(start)); lines = max(1, min(int(lines), 400))
    out, total = [], 0
    with target.open(encoding="utf-8", errors="replace") as f:
        for i, ln in enumerate(f, 1):
            total = i
            if start <= i < start + lines:
                out.append(ln.rstrip("\n")[:2000])
    end = start + len(out) - 1
    return f"[{path} · lines {start}-{end} of {total}]\n" + "\n".join(out)


class Auth:
    """Requires 'Authorization: Bearer <token>' on every call (tolerant of spacing and case in 'Bearer').
    Logs only the IP and the reason (no header / different token), never the token."""
    def __init__(self, app, token: str):
        self.app, self.token = app, token.strip().encode()

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            h = dict(scope.get("headers") or [])
            v = h.get(b"authorization", b"").strip()
            given = v[7:].strip() if v[:7].lower() == b"bearer " else b""
            if not hmac.compare_digest(given, self.token):
                ip = (scope.get("client") or ["?"])[0]
                reason = "no Authorization header" if not v else ("no 'Bearer '" if not given else f"different token ({len(given)} chars, expected {len(self.token)})")
                print(f"[auth] {ip} {scope.get('method')} {scope.get('path')}: {reason}", flush=True)
                await send({"type": "http.response.start", "status": 401, "headers": [(b"content-type", b"text/plain; charset=utf-8")]})
                await send({"type": "http.response.body", "body": b"wrong token (expected when opened in a browser)"})
                return
        await self.app(scope, receive, send)


HOST = "127.0.0.1"  # this machine only; think twice before changing it


def main():
    if not TOKEN_F.is_file():
        raise SystemExit(f"Token file is missing: {TOKEN_F}\nCreate it with: powershell -File create_token.ps1")
    if not MSG.is_dir():
        raise SystemExit(f"Messages folder is missing: {MSG}\nCreate messages/to_<agent>/ inside the project.")
    token = TOKEN_F.read_text(encoding="utf-8").strip()
    hosts = [f"localhost:{PORT}", f"127.0.0.1:{PORT}"]
    app = mcp.streamable_http_app(
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=True, allowed_hosts=hosts, allowed_origins=[]),
        host=HOST)
    print(f"Agent Mailbox MCP at http://{HOST}:{PORT}/mcp - project: {BASE}", flush=True)
    uvicorn.run(Auth(app, token), host=HOST, port=PORT, log_level="warning")


if __name__ == "__main__":
    main()
