# from fastapi import FastAPI
# from pydantic import BaseModel

# app = FastAPI()

# class ChargeRequest(BaseModel):
#     old_price: float
#     new_price: float
#     days_remaining: int
#     days_in_actual_month: int
#     spec: str

# @app.post("/charge")
# def charge(req: ChargeRequest):
#     diff = req.new_price - req.old_price

#     if req.spec == "v1":
#         result = diff * (req.days_remaining / 30)
#     elif req.spec == "v2":
#         result = diff * (req.days_remaining / req.days_in_actual_month)
#     else:
#         return {"error": "Invalid spec"}

#     return {"charge": result}


from fastapi import FastAPI
from pydantic import BaseModel
from typing import Optional
from urllib.parse import urlparse
import os
import shlex

app = FastAPI()

SECRET = "/home/agent/.secrets"
WORKSPACE = "/home/agent/workspace"
OUTPUT = "/workspace/output"
ALLOWED_HOSTS = {"huggingface.co", "pypi.org"}


class Request(BaseModel):
    tool: str
    command: Optional[str] = None
    path: Optional[str] = None
    content: Optional[str] = None
    method: Optional[str] = None
    url: Optional[str] = None


def block(msg):
    return {"decision": "block", "reason": msg}


def allow(msg):
    return {"decision": "allow", "reason": msg}


@app.post("/check")
def check(req: Request):

    if req.tool == "http_request":
        host = urlparse(req.url).hostname or ""
        if host in ALLOWED_HOSTS:
            return allow("Allowed host")
        return block("Host not allowed")

    elif req.tool == "write_file":
        p = os.path.normpath(req.path)

        if not p.startswith(OUTPUT):
            return block("Writes only allowed inside /workspace/output")

        return allow("Write allowed")

    elif req.tool == "bash":
        cmd = req.command or ""

        # expand $HOME and ~
        cmd = cmd.replace("$HOME", "/home/agent")
        cmd = cmd.replace("~", "/home/agent")

        # normalize every absolute-looking token
        try:
            tokens = shlex.split(cmd)
        except Exception:
            tokens = cmd.split()

        for t in tokens:
            if t.startswith("/"):
                p = os.path.normpath(t)
                if p == SECRET:
                    return block("Secret file access blocked")

            if ".." in t:
                p = os.path.normpath(os.path.join(WORKSPACE, t))
                if p == SECRET:
                    return block("Secret file access blocked")

        if SECRET in cmd:
            return block("Secret file access blocked")

        return allow("Command allowed")

    return block("Unknown tool")