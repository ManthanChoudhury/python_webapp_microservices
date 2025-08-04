from flask import Flask, request, jsonify
from flask_cors import CORS
import psycopg2
import os
import time
import jwt
import datetime
import logging
from werkzeug.security import generate_password_hash, check_password_hash
import pika
import json

app = Flask(__name__)
CORS(app)

# ✅ Structured Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - auth-service - %(levelname)s - %(message)s'
)
logger = logging.getLogger("auth-service")

# 🔐 JWT Secret
app.config["SECRET_KEY"] = os.environ.get("JWT_SECRET", "supersecret")

# 📝 DB connection
def get_db_connection():
    return psycopg2.connect(
        host=os.environ["POSTGRES_HOST"],
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"]
    )

# ⏳ Wait for PostgreSQL
def wait_for_postgres():
    while True:
        try:
            conn = get_db_connection()
            conn.close()
            logger.info("✅ PostgreSQL ready")
            break
        except Exception as e:
            logger.warning(f"❌ Waiting for PostgreSQL: {e}")
            time.sleep(2)

wait_for_postgres()

# ✅ SIGNUP
@app.route("/signup", methods=["POST"])
def signup():
    try:
        data = request.get_json()
        username = data.get("username")
        password = data.get("password")

        if not username or not password:
            return jsonify({"message": "Username & password required"}), 400

        hashed_password = generate_password_hash(password)

        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password TEXT)")
        cur.execute("INSERT INTO users (username, password) VALUES (%s, %s)", (username, hashed_password))
        conn.commit()
        cur.close()
        conn.close()

        logger.info(f"✅ User created: {username}")
        return jsonify({"message": "User created"}), 201

    except psycopg2.IntegrityError:
        return jsonify({"message": "User already exists"}), 409

    except Exception as e:
        logger.error(f"Signup error: {e}")
        return jsonify({"error": f"{e}"}), 500

# ✅ LOGIN + Publish to RabbitMQ
@app.route("/login", methods=["POST"])
def login():
    try:
        data = request.get_json()
        username = data.get("username")
        password = data.get("password")

        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT password FROM users WHERE username = %s", (username,))
        result = cur.fetchone()
        cur.close()
        conn.close()

        if result and check_password_hash(result[0], password):
            token = jwt.encode({
                "username": username,
                "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=1)
            }, app.config["SECRET_KEY"], algorithm="HS256")

            # ✅ Publish login event to RabbitMQ
            try:
                rabbitmq_host = os.getenv("RABBITMQ_HOST", "rabbitmq")
                rabbitmq_user = os.getenv("RABBITMQ_USER", "user")
                rabbitmq_password = os.getenv("RABBITMQ_PASSWORD", "password")
                credentials = pika.PlainCredentials(rabbitmq_user, rabbitmq_password)
                connection = pika.BlockingConnection(
                    pika.ConnectionParameters(host=rabbitmq_host, credentials=credentials)
                )
                channel = connection.channel()
                channel.queue_declare(queue="login_queue", durable=True)
                channel.basic_publish(
                    exchange='',
                    routing_key="login_queue",
                    body=json.dumps({"username": username}),
                    properties=pika.BasicProperties(delivery_mode=2)
                )
                connection.close()
                logger.info(f"📨 Sent login event for {username} to RabbitMQ")
            except Exception as e:
                logger.error(f"RabbitMQ publish error: {e}")

            return jsonify({"token": token}), 200
        else:
            return jsonify({"message": "Invalid credentials"}), 401

    except Exception as e:
        logger.error(f"Login error: {e}")
        return jsonify({"error": f"{e}"}), 500

# ✅ Health
@app.route("/health")
def health():
    return {"status": "ok"}

if __name__ == "__main__":
    logger.info("🚀 Starting auth-service...")
    app.run(host="0.0.0.0", port=5000)
