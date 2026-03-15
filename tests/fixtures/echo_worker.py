"""Echo worker — minimal conforming subprocess for media worker tests.

Reads JSON-line requests from stdin, writes JSON-line responses to stdout.
Handles: ping, shutdown, render, slow (artificial delay), crash, stderr_noise.
"""

import json
import sys
import time


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue

        req_id = req.get("id", "unknown")
        method = req.get("method", "")
        params = req.get("params", {})

        if method == "ping":
            resp = {"id": req_id, "result": {"status": "ok"}, "metadata": {}}
        elif method == "shutdown":
            resp = {"id": req_id, "result": {"status": "ok"}, "metadata": {}}
            print(json.dumps(resp), flush=True)
            break
        elif method == "render":
            resp = {
                "id": req_id,
                "result": {
                    "image_path": "/tmp/test.png",
                    "width": params.get("width", 512),
                    "height": params.get("height", 512),
                },
                "metadata": {"elapsed_ms": 100, "model": "echo"},
            }
        elif method == "slow":
            delay = params.get("delay", 5)
            time.sleep(delay)
            resp = {"id": req_id, "result": {"status": "ok"}, "metadata": {}}
        elif method == "crash":
            sys.exit(1)
        elif method == "stderr_noise":
            print("DEBUG: this goes to stderr", file=sys.stderr, flush=True)
            resp = {"id": req_id, "result": {"status": "ok"}, "metadata": {}}
        elif method == "malformed":
            # Write garbage to stdout to test malformed response handling
            print("THIS IS NOT JSON", flush=True)
            resp = {"id": req_id, "result": {"status": "ok"}, "metadata": {}}
        else:
            resp = {
                "id": req_id,
                "error": {"code": "UNKNOWN_METHOD", "message": f"Unknown: {method}"},
                "metadata": {},
            }

        print(json.dumps(resp), flush=True)


if __name__ == "__main__":
    main()
