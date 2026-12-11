#!/usr/bin/env python3
"""End-to-end test for Agent Mailbox MCP. Usage: venv\\Scripts\\python test_client.py [url] [--list-only]

Reads the token from the same file as the server (MAILBOX_TOKEN or ~/.config/agent_mailbox/token).
Runs against example_project: sends a note, reads the inbox, reads a file and checks the guards.
"""
import asyncio, os, pathlib, sys
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.shared._httpx_utils import create_mcp_http_client

args = [a for a in sys.argv[1:] if not a.startswith("--")]
URL = args[0] if args else "http://127.0.0.1:8770/mcp"
TOKEN_F = pathlib.Path(os.environ.get("MAILBOX_TOKEN", "~/.config/agent_mailbox/token")).expanduser()
TOKEN = TOKEN_F.read_text(encoding="utf-8").strip()


def txt(r):
    return " | ".join(getattr(c, "text", str(c)) for c in r.content)


async def main():
    http = create_mcp_http_client(headers={"Authorization": f"Bearer {TOKEN}"})
    async with streamable_http_client(URL, http_client=http) as (rd, wr, *_):
        async with ClientSession(rd, wr) as s:
            await s.initialize()
            print("tools:", [t.name for t in (await s.list_tools()).tools])
            if "--list-only" in sys.argv:
                return
            print(txt(await s.call_tool("send_note", {"sender": "claude", "to": "codex", "subject": "Mailbox test", "read": "docs/RESUME.md"})))
            print(txt(await s.call_tool("send_note", {"sender": "claude", "to": "nobody", "subject": "x", "read": "y"})))
            box = await s.call_tool("my_inbox", {"who": "codex"})
            print("inbox:", txt(box))
            note = box.structured_content["result"][0]["file"]
            print(txt(await s.call_tool("read_file", {"path": "docs/RESUME.md"})))
            print(txt(await s.call_tool("read_file", {"path": "memory/key.txt"})))
            print(txt(await s.call_tool("read_file", {"path": "../../etc/passwd"})))
            print(txt(await s.call_tool("mark_read", {"file": note})))
            print(txt(await s.call_tool("mark_read", {"file": "to_codex/2026-01-15_05_task.md"})))
            print("inbox after:", txt(await s.call_tool("my_inbox", {"who": "codex"})))

asyncio.run(main())
