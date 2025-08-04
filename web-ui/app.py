from flask import Flask, send_from_directory
import logging
import os

app = Flask(__name__)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("static-web-ui")

STATIC_DIR = os.getenv("STATIC_DIR", "/data")

@app.route("/")
def index():
    logger.info("Serving index.html")
    return send_from_directory(STATIC_DIR, "index.html")

@app.route("/<path:filename>")
def static_files(filename):
    logger.info(f"Serving static file: {filename}")
    return send_from_directory(STATIC_DIR, filename)

@app.route("/health")
def health():
    logger.info("Health check OK")
    return {"status": "ok"}

if __name__ == "__main__":
    logger.info("Starting static-web-ui service")
    app.run(host="0.0.0.0", port=80)
