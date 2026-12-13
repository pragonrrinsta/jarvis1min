"""POST /api/command {"text": "open chrome"} -> {"ok": true, "reply": "Opening Chrome."}
Files in ./static are served at "/" (put your UI there). Local machine only."""
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import core
from core import Jarvis

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
                   allow_methods=["*"], allow_headers=["*"])
jarvis = Jarvis()


class Command(BaseModel):
    text: str


@app.post("/api/command")
def command(cmd: Command):
    return jarvis.open(cmd.text)


@app.get("/api/status")
def status():
    return {"apps": sorted(jarvis.apps), "ai": jarvis.ai, "model": core.MODEL, "system": core.SYSTEM}


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True))
