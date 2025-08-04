# ✅ FINAL: auth_service/app.py with full Redis integration
from flask import Flask, request, jsonify
from flask_cors import CORS
import psycopg2
import os
import time
import jwt
import datetime
import logging
import pika
import json
import redis
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
CORS(app)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - auth-service - %(levelname)s - %(message)s'
)
logger = logging.getLogger("auth-service")

app.config["SECRET_KEY"] = os.environ.get("JWT_SECRET", "supersecret")

REDIS_HOST = os.getenv("REDIS_HOST", "redis")
redis_conn = redis.Redis(host=REDIS_HOST, port=6379)


def get_db_connection():
    return psycopg2.connect(
        host=os.environ["POSTGRES_HOST"],
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"]
    )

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

# Redis-based throttle
MAX_ATTEMPTS = 5
BLOCK_SECONDS = 300

def is_user_throttled(username):
    key = f"login_attempts:{username}"
    attempts = redis_conn.get(key)
    if attempts and int(attempts) >= MAX_ATTEMPTS:
        return True
    return False

def increment_login_attempt(username):
    key = f"login_attempts:{username}"
    redis_conn.incr(key)
    redis_conn.expire(key, BLOCK_SECONDS)

def reset_login_attempts(username):
    redis_conn.delete(f"login_attempts:{username}")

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

        redis_conn.set(f"user:exists:{username}", 1)

        logger.info(f"✅ User created: {username}")
        return jsonify({"message": "User created"}), 201

    except psycopg2.IntegrityError:
        return jsonify({"message": "User already exists"}), 409

    except Exception as e:
        logger.error(f"Signup error: {e}")
        return jsonify({"error": f"{e}"}), 500

@app.route("/login", methods=["POST"])
def login():
    try:
        data = request.get_json()
        username = data.get("username")
        password = data.get("password")

        if is_user_throttled(username):
            return jsonify({"message": "Too many failed attempts. Try again later."}), 429

        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT password FROM users WHERE username = %s", (username,))
        result = cur.fetchone()
        cur.close()
        conn.close()

        if result and check_password_hash(result[0], password):
            reset_login_attempts(username)
            token = jwt.encode({
                "username": username,
                "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=1)
            }, app.config["SECRET_KEY"], algorithm="HS256")

            redis_conn.setex(f"session:{username}", 3600, token)

            try:
                rabbitmq_host = os.getenv("RABBITMQ_HOST", "rabbitmq")
                rabbitmq_user = os.getenv("RABBITMQ_USER", "user")
                rabbitmq_password = os.getenv("RABBITMQ_PASSWORD", "password")
                credentials = pika.PlainCredentials(rabbitmq_user, rabbitmq_password)
                connection = pika.BlockingConnection(pika.ConnectionParameters(host=rabbitmq_host, credentials=credentials))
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
            increment_login_attempt(username)
            return jsonify({"message": "Invalid credentials"}), 401

    except Exception as e:
        logger.error(f"Login error: {e}")
        return jsonify({"error": f"{e}"}), 500

@app.route("/health")
def health():
    return {"status": "ok"}

if __name__ == "__main__":
    logger.info("🚀 Starting auth-service...")
    app.run(host="0.0.0.0", port=5000)
