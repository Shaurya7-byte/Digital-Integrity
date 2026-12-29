"""Run this extracted copy locally. First launch on Windows: py -3.15 run_local.py --setup"""
import argparse
import http.client
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import venv
import webbrowser

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
LOCAL = "127.0.0.1"
API = 8015
UI = 8515
ENV = ROOT / ".venv"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def wait_for(process, port, path):
    for _ in range(240):
        if process.poll() is not None:
            raise RuntimeError(f"Server on {port} stopped. Check the messages above.")
        conn = http.client.HTTPConnection(LOCAL, port, timeout=1)
        try:
            conn.request("GET", path)
            r = conn.getresponse()
            if r.status == 200:
                if port == API and not {"/api/v1/copyright/review", "/api/v1/text/compare", "/api/v1/text/compare-files",
                                        "/api/v1/images/compare", "/api/v1/phishing/analyze"}.issubset(json.loads(r.read())["paths"]):
                    raise RuntimeError("The expected comparison routes were not loaded.")
                return
        except (OSError, http.client.HTTPException):
            pass
        finally:
            conn.close()
        time.sleep(.25)
    raise RuntimeError(f"Server on {port} did not become ready.")


def run():
    parser = argparse.ArgumentParser(description="Run the reviewed EDI app locally.")
    parser.add_argument("--setup",action="store_true",help="Create .venv and install dependencies in it.")
    parser.add_argument("--start",action="store_true",help="Install dependencies on first launch, then start.")
    parser.add_argument("--test",action="store_true",help="Run backend tests instead of starting the app.")
    parser.add_argument("--no-browser",action="store_true",help="Do not launch the browser.")
    opts = parser.parse_args()
    env = dict(os.environ, EDI_LOCAL_PORT=str(API), PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1")
    env.pop("PYTHONPATH",None)
    ready = ENV / ".edi_review_ready"
    if opts.setup or (opts.start and (not ready.exists() or not PYTHON.exists())):
        if not PYTHON.exists():
            print("Creating a separate Python environment...", flush=True)
            venv.create(ENV,with_pip=True)
        subprocess.run([str(PYTHON),"-m","pip","install","-r","requirements.txt"],cwd=ROOT,env=env,check=True)
        ready.touch()
    if not PYTHON.exists():
        raise RuntimeError("First launch requires --setup. On Windows run py -3.15 run_local.py --setup")
    if opts.test:
        subprocess.run([str(PYTHON),"-m","unittest","discover","-s","tests","-v"],cwd=BACKEND,env=env,check=True)
        return
    for port in [API,UI]:
        with socket.socket() as check:
            try:
                check.bind((LOCAL,port))
            except OSError as exc:
                raise RuntimeError(f"Port {port} is busy. Close the previous reviewed app and retry.") from exc
    services = []
    try:
        services.append(subprocess.Popen([str(PYTHON),"-m","uvicorn","main:app","--host",LOCAL,
                                          "--port",str(API)],cwd=BACKEND,env=env))
        wait_for(services[0],API,"/openapi.json")
        services.append(subprocess.Popen([str(PYTHON),"-m","streamlit","run","frontend/digital_integrity.py",
            "--server.headless=true","--server.address="+LOCAL,"--server.port="+str(UI),
            "--browser.gatherUsageStats=false"],cwd=ROOT,env=env))
        wait_for(services[1],UI,"/_stcore/health")
        url=f"http://{LOCAL}:{UI}/copyright"
        print(f"Copyright review is ready at {url}  |  Ctrl+C stops both services.",flush=True)
        if not opts.no_browser:
            webbrowser.open(url)
        while all(p.poll() is None for p in services):
            time.sleep(.5)
    finally:
        for proc in reversed(services):
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=6)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


if __name__=="__main__":
    try:
        run()
    except KeyboardInterrupt:
        print("Stopped.")
    except (OSError,RuntimeError,subprocess.CalledProcessError) as error:
        sys.exit(f"Could not complete the command. {error}")
