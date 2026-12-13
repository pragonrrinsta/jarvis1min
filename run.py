import threading
import time
import webbrowser

import uvicorn

HOST, PORT = "127.0.0.1", 8765

if __name__ == "__main__":
    threading.Thread(
        target=lambda: (time.sleep(1.2), webbrowser.open(f"http://{HOST}:{PORT}")), daemon=True
    ).start()
    uvicorn.run("server:app", host=HOST, port=PORT, log_level="warning")
