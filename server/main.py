"""Entry point: starts PostgreSQL (if needed), the web server, and opens the browser."""
import os, sys, threading, time, webbrowser
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import uvicorn
import engine

PORT = int(os.environ.get("DBD_PORT", "8765"))

def main():
    print("Starting PostgreSQL 18 ...", flush=True)
    engine.ensure_cluster()
    print("Preparing practice databases (first start takes a minute) ...", flush=True)
    for ds in ["voltia", "academy", "rental", "plant", "boxoffice", "clinic", "empty"]:
        for v in engine.dataset_variants(ds):
            engine.ensure_template(ds, v)
    url = f"http://127.0.0.1:{PORT}/"
    if "--no-browser" not in sys.argv:
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    print(f"Ready: {url}  (Ctrl+C to stop)", flush=True)
    try:
        uvicorn.run("app:app", host="127.0.0.1", port=PORT, log_level="warning")
    finally:
        if "--keep-db" not in sys.argv:
            print("Stopping PostgreSQL ...", flush=True)
            engine.stop_cluster()

if __name__ == "__main__":
    main()
