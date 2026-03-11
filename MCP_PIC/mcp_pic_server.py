import argparse
import base64
import json
import mimetypes
import socket
import sys
import threading
from pathlib import Path
from typing import Any, Dict, Optional, TextIO


PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "mcp-pic"
SERVER_VERSION = "0.1.0"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 20050

TOOL_NAME = "read_image"


def _log(message: str) -> None:
    sys.stderr.write(message + "\n")
    sys.stderr.flush()


def _make_tool_def() -> Dict[str, Any]:
    return {
        "name": TOOL_NAME,
        "description": "Read an image from an absolute path and return it as a data URL for LLM vision.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Absolute path to an image file on the local filesystem.",
                }
            },
            "required": ["path"],
        },
    }


def _read_image(path: str) -> Dict[str, Any]:
    if not path:
        raise ValueError("Missing 'path'")

    image_path = Path(path)
    if not image_path.is_absolute():
        raise ValueError("Path must be absolute")

    if not image_path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    if not image_path.is_file():
        raise ValueError("Path must be a file")

    mime_type, _ = mimetypes.guess_type(str(image_path))
    if not mime_type:
        mime_type = "application/octet-stream"

    with image_path.open("rb") as f:
        data = f.read()

    b64 = base64.b64encode(data).decode("ascii")
    data_url = f"data:{mime_type};base64,{b64}"

    # GorAI_LLMClient expects OpenAI-style image_url items
    return {
        "content": [
            {
                "type": "image_url",
                "image_url": {"url": data_url},
            }
        ]
    }


def _handle_request(request: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    method = request.get("method")
    params = request.get("params") or {}

    if method == "initialize":
        return {
            "protocolVersion": PROTOCOL_VERSION,
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            "capabilities": {"tools": {"listChanged": False}, "resources": {"listChanged": False}},
        }

    if method == "tools/list":
        return {"tools": [_make_tool_def()]}

    if method == "resources/list":
        return {"resources": []}

    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments") or {}
        if name != TOOL_NAME:
            raise ValueError(f"Unknown tool: {name}")
        return _read_image(arguments.get("path"))

    if method in ("shutdown", "exit", "notifications/initialized"):
        return {}

    raise ValueError(f"Method not found: {method}")


def _send_response(writer: TextIO, response: Dict[str, Any]) -> None:
    writer.write(json.dumps(response, ensure_ascii=False) + "\n")
    writer.flush()


def _process_stream(reader: TextIO, writer: TextIO) -> None:
    for line in reader:
        line = line.strip()
        if not line:
            continue

        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            _log(f"Invalid JSON: {line[:200]}")
            continue

        request_id = request.get("id")
        method = request.get("method")

        if not method:
            continue

        # Notifications have no id and should not be responded to
        if request_id is None:
            try:
                _handle_request(request)
            except Exception:
                pass
            continue

        response: Dict[str, Any] = {"jsonrpc": "2.0", "id": request_id}
        try:
            result = _handle_request(request)
            response["result"] = result
        except Exception as exc:
            response["error"] = {
                "code": -32000,
                "message": str(exc),
            }

        _send_response(writer, response)


def _serve_stdio() -> None:
    try:
        sys.stdin.reconfigure(encoding="utf-8")
        sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    except Exception:
        pass

    _process_stream(sys.stdin, sys.stdout)


def _handle_tcp_client(conn: socket.socket, addr: tuple) -> None:
    with conn:
        reader = conn.makefile("r", encoding="utf-8", newline="\n")
        writer = conn.makefile("w", encoding="utf-8", newline="\n")
        _log(f"Client connected: {addr}")
        try:
            _process_stream(reader, writer)
        finally:
            _log(f"Client disconnected: {addr}")


def _serve_tcp(host: str, port: int) -> None:
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((host, port))
    server.listen(5)
    _log(f"MCP server listening on {host}:{port}")

    while True:
        conn, addr = server.accept()
        thread = threading.Thread(target=_handle_tcp_client, args=(conn, addr), daemon=True)
        thread.start()


def main() -> None:
    parser = argparse.ArgumentParser(description="MCP image server (stdio by default).")
    parser.add_argument(
        "--tcp",
        action="store_true",
        help="Enable TCP transport (binds a local port).",
    )
    parser.add_argument("--host", default=DEFAULT_HOST, help="TCP host (default: 127.0.0.1).")
    parser.add_argument("--port", default=DEFAULT_PORT, type=int, help="TCP port (default: 20050).")
    args = parser.parse_args()

    if args.tcp:
        _serve_tcp(args.host, args.port)
    else:
        _serve_stdio()


if __name__ == "__main__":
    main()
