from flask import Flask
import socket

app = Flask(__name__)

@app.route("/")
def hello():
    return f"Hello from Fleet Manager Automated Deployments POC! Served by pod: {socket.gethostname()}\n"

@app.route("/healthz")
def healthz():
    return "ok\n"

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
