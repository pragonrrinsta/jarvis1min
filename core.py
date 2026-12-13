"""Jarvis: chats and opens apps."""
import difflib
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import urllib.request
from pathlib import Path

SYSTEM = platform.system()  # Windows | Darwin | Linux

def _load_env():
    f = Path(__file__).parent / ".env"
    if f.is_file():
        for line in f.read_text(encoding="utf-8", errors="ignore").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))


_load_env()
API_KEY = os.environ.get("GEMINI_API_KEY", "")
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")

BUILTIN = {
    "Windows": {"calculator": "calc.exe", "notepad": "notepad.exe", "paint": "mspaint.exe",
                "task manager": "taskmgr.exe", "file explorer": "explorer.exe",
                "command prompt": "cmd.exe", "powershell": "powershell.exe",
                "settings": "ms-settings:"},
    "Darwin": {"calculator": "Calculator", "terminal": "Terminal", "finder": "Finder",
               "settings": "System Settings"},
    "Linux": {"calculator": "gnome-calculator", "terminal": "gnome-terminal",
              "files": "nautilus", "settings": "gnome-control-center"},
}


def _start_apps() -> list:
    cmd = "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | ConvertTo-Json -Compress"
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True,
                             encoding="utf-8", timeout=30, check=True).stdout
        data = json.loads(out)
        return [(a["Name"], a["AppID"]) for a in (data if isinstance(data, list) else [data])]
    except Exception as e:
        print(f"[apps] couldn't list Store apps: {e}")
        return []


def _discover() -> dict:
    found = {}
    if SYSTEM == "Windows":
        roots = [Path(os.environ.get("ProgramData", "C:/ProgramData")) / "Microsoft/Windows/Start Menu/Programs",
                 Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs"]
        for r in roots:
            if r.is_dir():
                for p in r.rglob("*.lnk"):
                    found.setdefault(p.stem.lower(), str(p))
        # Desktop shortcuts (games often only appear here, as .url files)
        desktops = [Path.home() / "Desktop", Path.home() / "OneDrive/Desktop",
                    Path(os.environ.get("PUBLIC", "C:/Users/Public")) / "Desktop"]
        for d in desktops:
            if d.is_dir():
                for p in d.iterdir():
                    if p.suffix.lower() in (".lnk", ".url"):
                        found.setdefault(p.stem.lower(), str(p))
        # Everything else in the Start menu, including Microsoft Store apps
        for name, app_id in _start_apps():
            found.setdefault(name.lower(), "shell:AppsFolder\\" + app_id)
    elif SYSTEM == "Darwin":
        for r in ("/Applications", "/Applications/Utilities", "/System/Applications",
                  "/System/Applications/Utilities", str(Path.home() / "Applications")):
            if os.path.isdir(r):
                for n in os.listdir(r):
                    if n.endswith(".app"):
                        found.setdefault(n[:-4].lower(), n[:-4])
    else:
        for d in ("/usr/share/applications", str(Path.home() / ".local/share/applications"),
                  "/var/lib/flatpak/exports/share/applications", "/var/lib/snapd/desktop/applications"):
            if not os.path.isdir(d):
                continue
            for f in os.listdir(d):
                if not f.endswith(".desktop"):
                    continue
                name = exe = None
                try:
                    with open(os.path.join(d, f), encoding="utf-8", errors="ignore") as fh:
                        for line in fh:
                            if line.startswith("[") and "Desktop Entry" not in line:
                                break
                            if line.startswith("Name=") and not name:
                                name = line[5:].strip()
                            elif line.startswith("Exec=") and not exe:
                                exe = line[5:].strip()
                except OSError:
                    continue
                if name and exe:
                    found.setdefault(name.lower(), exe)
    return found


class Jarvis:
    def __init__(self):
        self.ai = "ready" if API_KEY else "no key"
        self.history = []
        self.apps = {**_discover(), **BUILTIN.get(SYSTEM, {})}

    def _remember(self, text: str, reply: str):
        """Keep the last 10 exchanges so follow-up questions make sense."""
        self.history = (self.history + [("user", text), ("model", json.dumps({"reply": reply}))])[-20:]

    def _resolve(self, q: str):
        q = q.lower().strip()
        if not q:
            return None
        if q in self.apps:
            return q
        starts = [n for n in self.apps if n.startswith(q)]
        if starts:
            return min(starts, key=len)
        words = [n for n in self.apps if re.search(rf"\b{re.escape(q)}\b", n)]
        if words:
            return min(words, key=len)
        close = difflib.get_close_matches(q, list(self.apps), n=1, cutoff=0.7)
        return close[0] if close else None

    def _launch(self, target: str):
        if SYSTEM == "Windows":
            os.startfile(target)  # type: ignore[attr-defined]
        elif SYSTEM == "Darwin":
            subprocess.Popen(["open", target] if os.path.exists(target) else ["open", "-a", target])
        else:
            argv = shlex.split(re.sub(r"\s%[a-zA-Z]", "", target))
            if not argv or not shutil.which(argv[0]):
                raise FileNotFoundError(argv[0] if argv else target)
            subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)

    def _ask_gemini(self, text: str):
        """Ask Gemini to chat and/or pick apps. Returns (app names, reply), or None if unavailable."""
        if not API_KEY:
            return None
        system = ("You are Jarvis, a friendly, concise assistant that can chat and open apps. "
                  "You cannot do anything else on this computer, so never claim that you did. "
                  'Reply with JSON only: {"apps": [], "reply": ""}. "apps" lists names copied exactly '
                  "from the installed list, only when the latest message asks to open something. "
                  '"reply" is your plain-text answer (no Markdown). When opening apps, leave it empty '
                  "unless the user also asked something else.\nInstalled apps: "
                  + json.dumps(sorted(self.apps)))
        turns = self.history + [("user", text)]
        body = json.dumps({"systemInstruction": {"parts": [{"text": system}]},
                           "contents": [{"role": r, "parts": [{"text": t}]} for r, t in turns],
                           "generationConfig": {"responseMimeType": "application/json"}}).encode()
        req = urllib.request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
            data=body, headers={"Content-Type": "application/json", "x-goog-api-key": API_KEY})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                out = json.load(r)
            parts = out["candidates"][0]["content"]["parts"]
            data = json.loads("".join(p.get("text", "") for p in parts if not p.get("thought")))
            self.ai = "ready"
            return ([str(a) for a in data.get("apps") or [] if str(a).strip()],
                    str(data.get("reply") or "").strip())
        except Exception as e:
            self.ai = "unreachable"
            print(f"[gemini] unavailable, using basic matching: {e}")
            return None

    def _parse_basic(self, text: str):
        t = text.lower().strip().rstrip(".!?")
        t = re.sub(r"^(?:(?:hey|ok|okay)[\s,]+)?(?:jarvis[\s,]*)?(?:please[\s,]+)?"
                   r"(?:(?:can|could) you[\s,]+)?(?:please[\s,]+)?", "", t)
        m = re.match(r"(?:open|launch|start|run)\s+(?:up\s+)?(.+?)(?:\s+(?:app|please))?$", t)
        if not m:
            return []
        return [re.sub(r"^(?:the|my)\s+", "", x).strip()
                for x in re.split(r"\s*(?:,|\band\b)\s*", m.group(1)) if x.strip()]

    def open(self, text: str) -> dict:
        """'open chrome and spotify' -> opens both. Returns {ok, reply}."""
        answer = self._ask_gemini(text)
        names, chat = answer if answer else (self._parse_basic(text), "")
        if not names:
            if chat:
                self._remember(text, chat)
                return {"ok": True, "reply": chat}
            why = ("Add GEMINI_API_KEY to .env to chat." if not API_KEY
                   else "I can't chat right now. Check the Jarvis window for the Gemini error.")
            return {"ok": False, "reply": why}
        done, failed = [], []
        for n in names:
            match = self._resolve(n)
            try:
                if not match:
                    raise LookupError
                self._launch(self.apps[match])
                done.append(match.title())
            except Exception:
                failed.append(n)
        parts = [chat] if chat else []
        if done:
            parts.append("Opening " + ", ".join(done) + ".")
        if failed:
            parts.append("Couldn't open " + ", ".join(failed) + ".")
        reply = " ".join(parts)
        self._remember(text, reply)
        return {"ok": not failed, "reply": reply}
