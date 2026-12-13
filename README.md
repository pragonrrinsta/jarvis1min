# Jarvis – chats and opens apps

1. Double-click **Start Jarvis.bat**
2. First time only: paste your Gemini API key (https://aistudio.google.com/apikey) and press Enter
3. Jarvis starts and opens http://127.0.0.1:8765

Say or type things like: "open chrome", "launch spotify and notepad", "I want to write some code".

## Change the UI
Edit `static/index.html` (or replace it) and refresh the page. Your UI only needs to call:

    POST /api/command   {"text": "open chrome"}   ->   {"ok": true, "reply": "Opening Chrome."}

## Change the API key
Delete the `.env` file and run the .bat again.

## Notes
- Gemini chats and picks *which installed app* you mean. It can't run commands.
- Your messages and installed app names are sent to Google.
- If Gemini is unreachable, Jarvis falls back to basic "open <app>" matching.
- Optional: add `GEMINI_MODEL=<model name>` to `.env` to use a different model.
