"""
TruthLens MCP Server — standalone stdio JSON-RPC 2.0 server implementing the
Model Context Protocol so any MCP-compatible client (Claude Desktop, an IDE
agent, another agent framework) can call TruthLens as a tool.

Run directly:
    python mcp_server.py

Then point an MCP client at this process over stdio. This is the CLI-facing
counterpart to the /mcp/manifest and /mcp/rpc HTTP routes in main.py — same
pipeline, two transports.
"""

import sys
import json
import asyncio
from dotenv import load_dotenv
load_dotenv()

from agents import run_pipeline

TOOLS = [
    {
        "name": "fact_check",
        "description": "Analyze text or a URL for misinformation and return a credibility report",
        "inputSchema": {
            "type": "object",
            "properties": {
                "content": {"type": "string", "description": "Text or URL to fact-check"}
            },
            "required": ["content"],
        },
    }
]


async def handle_request(req: dict) -> dict:
    method = req.get("method")
    req_id = req.get("id")

    if method == "initialize":
        result = {
            "protocolVersion": "2024-11-05",
            "serverInfo": {"name": "truthlens", "version": "2.0.0"},
            "capabilities": {"tools": {}},
        }
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        params = req.get("params", {})
        if params.get("name") != "fact_check":
            return {"jsonrpc": "2.0", "id": req_id,
                    "error": {"code": -32602, "message": "Unknown tool"}}
        content = params.get("arguments", {}).get("content", "")
        report = await run_pipeline(content)
        result = {"content": [{"type": "text", "text": json.dumps(report)}]}
    else:
        return {"jsonrpc": "2.0", "id": req_id,
                "error": {"code": -32601, "message": f"Unknown method {method}"}}

    return {"jsonrpc": "2.0", "id": req_id, "result": result}


async def main():
    loop = asyncio.get_event_loop()
    while True:
        line = await loop.run_in_executor(None, sys.stdin.readline)
        if not line:
            break
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = await handle_request(req)
        print(json.dumps(resp), flush=True)


if __name__ == "__main__":
    asyncio.run(main())
