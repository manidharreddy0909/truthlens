"""
TruthLens API — FastAPI backend wrapping the ADK multi-agent pipeline.
"""

import os
from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

from agents import run_pipeline, rate_limit, sanitize_input

app = FastAPI(
    title="TruthLens API",
    description="Multi-agent misinformation detection built on Google ADK + Gemini 2.0 Flash",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class AnalyzeRequest(BaseModel):
    content: str


@app.post("/analyze")
async def analyze(req: AnalyzeRequest, request: Request):
    ip = request.client.host if request.client else "unknown"

    if not rate_limit(ip):
        raise HTTPException(429, "Rate limit exceeded. Try again in a minute.")

    clean_input = sanitize_input(req.content)
    if len(clean_input.strip()) < 10:
        raise HTTPException(400, "Input too short to analyze.")

    try:
        report = await run_pipeline(req.content)
        return JSONResponse(content=report)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Pipeline error: {e}")


# ── MCP Server endpoint (mandatory concept) ──────────────────────────────────
# Exposes TruthLens as an MCP-compatible tool over JSON-RPC 2.0, so any MCP
# client (Claude, another agent, an IDE) can call `fact_check` as a tool.
# This mirrors the same JSON-RPC methods used by mcp_server.py's stdio server,
# but reachable over HTTP for the web demo.
@app.get("/mcp/manifest")
async def mcp_manifest():
    return {
        "schema_version": "v1",
        "name": "truthlens",
        "description": "Fact-check any article, headline, or URL using a multi-agent AI pipeline",
        "tools": [
            {
                "name": "fact_check",
                "description": "Analyze text or a URL for misinformation and return a credibility report",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "content": {"type": "string", "description": "Text or URL to fact-check"}
                    },
                    "required": ["content"],
                },
            }
        ],
    }


@app.post("/mcp/rpc")
async def mcp_rpc(request: Request):
    """Minimal JSON-RPC 2.0 endpoint implementing MCP's initialize / tools.list /
    tools.call methods over HTTP, for clients that speak MCP-over-HTTP."""
    body = await request.json()
    method = body.get("method")
    req_id = body.get("id")

    if method == "initialize":
        result = {"protocolVersion": "2024-11-05", "serverInfo": {"name": "truthlens", "version": "2.0.0"}}
    elif method == "tools/list":
        manifest = await mcp_manifest()
        result = {"tools": manifest["tools"]}
    elif method == "tools/call":
        params = body.get("params", {})
        content = params.get("arguments", {}).get("content", "")
        if not content:
            return JSONResponse({"jsonrpc": "2.0", "id": req_id,
                                  "error": {"code": -32602, "message": "Missing 'content' argument"}})
        report = await run_pipeline(content)
        result = {"content": [{"type": "text", "text": str(report)}]}
    else:
        return JSONResponse({"jsonrpc": "2.0", "id": req_id,
                              "error": {"code": -32601, "message": f"Unknown method {method}"}})

    return JSONResponse({"jsonrpc": "2.0", "id": req_id, "result": result})


@app.get("/health")
async def health():
    return {"status": "ok", "version": "2.0.0"}


@app.get("/", response_class=HTMLResponse)
async def root():
    try:
        with open("templates/index.html", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return "<h1>TruthLens API Running</h1><p>Visit /docs for API documentation.</p>"
