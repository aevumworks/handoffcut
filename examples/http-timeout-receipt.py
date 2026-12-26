"""Native loopback HTTP timeout and independent SQLite receiver evidence."""
from contextlib import closing
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import socket
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
import threading

ROOT=Path(__file__).resolve().parents[1]


def summary(rows, complete):
    export={"complete":complete,"effects":[{"authority":"demo-http-receiver",
            "effectId":str(effect_id),"matches":version=="v2"} for effect_id,version in rows]}
    result=subprocess.run(["node",str(ROOT/"cli.mjs"),"receipt-summary","-"],
                          input=json.dumps(export),text=True,capture_output=True,check=True,timeout=10)
    return json.loads(result.stdout)


def reply_to_closed_client(handler):
    """The fixture has observed timeout and closed the client before reply."""
    try:
        handler.send_response(200)
        handler.send_header("Content-Length","2")
        handler.end_headers()
        handler.wfile.write(b"ok")
    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
        # Windows may report WSAECONNABORTED (10053) rather than a broken
        # pipe/reset. Ignore only a disconnect during the response write,
        # not failures while accepting the request or committing an effect.
        pass


def run_case(db_path, mode):
    ready, release, done=threading.Event(),threading.Event(),threading.Event()
    errors=[]
    with closing(sqlite3.connect(db_path)) as db:
        db.execute("CREATE TABLE effects (id INTEGER PRIMARY KEY, version TEXT)")
        db.commit()

    def commit():
        with closing(sqlite3.connect(db_path)) as db:
            db.execute("INSERT INTO effects(version) VALUES ('v2')")
            db.commit()

    def observe(complete):
        with closing(sqlite3.connect(db_path)) as db:
            rows=db.execute("SELECT id,version FROM effects ORDER BY id").fetchall()
        return {"committed_rows":len(rows),"receipt":summary(rows,complete)}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*_):
            pass
        def do_POST(self):
            try:
                if self.rfile.read(int(self.headers["Content-Length"]))!=b"demo":
                    raise ValueError("unexpected closed fixture input")
                if mode=="committed_before_timeout":
                    commit()
                ready.set()
                if not release.wait(5):
                    raise TimeoutError("fixture release unavailable")
                if mode=="committed_after_timeout":
                    commit()
                # The client has already closed its connection. Successful or
                # failed response write is not interpreted as a delivery receipt.
                reply_to_closed_client(self)
            except Exception as exc:
                errors.append(repr(exc))
                ready.set()
            finally:
                done.set()

    with HTTPServer(("127.0.0.1",0),Handler) as server:
        thread=threading.Thread(target=server.handle_request,daemon=True)
        thread.start()
        try:
            with socket.create_connection(server.server_address,timeout=5) as client:
                client.sendall(b"POST /fixture HTTP/1.1\r\nHost: localhost\r\nContent-Length: 4\r\nConnection: close\r\n\r\ndemo")
                if not ready.wait(5) or errors:
                    raise AssertionError("handler did not reach declared gate")
                client.settimeout(.1)
                try:
                    client.recv(1)
                except TimeoutError:
                    observed_error="TimeoutError"
                else:
                    raise AssertionError("unexpected response before release")
            at_timeout=observe(False)
        finally:
            release.set()
            if not done.wait(5):
                raise AssertionError("handler did not settle")
            thread.join(5)
        if errors:
            raise AssertionError(errors)
    after=observe(True)
    return {"client_error":observed_error,"at_timeout":at_timeout,"after_settlement":after}


def replay():
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        return {mode:run_case(root/(mode+".sqlite"),mode) for mode in
                ("committed_before_timeout","never_committed","committed_after_timeout")}


if __name__=="__main__":
    print(json.dumps(replay(),indent=2))
