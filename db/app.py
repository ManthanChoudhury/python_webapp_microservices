from flask import Flask, jsonify
import pika
import json
import psycopg2
import redis
import threading
import os
import time
import logging

app = Flask(__name__)

# 📦 Environment
RABBITMQ_HOST = os.getenv("RABBITMQ_HOST", "rabbitmq")
RABBITMQ_USER = os.getenv("RABBITMQ_USER", "user")
RABBITMQ_PASSWORD = os.getenv("RABBITMQ_PASSWORD", "password")
RABBITMQ_QUEUE = os.getenv("RABBITMQ_QUEUE", "login_queue")
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "postgres")
POSTGRES_DB = os.getenv("POSTGRES_DB", "users")
POSTGRES_USER = os.getenv("POSTGRES_USER", "admin")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "admin123")
REDIS_HOST = os.getenv("REDIS_HOST", "redis")

# 🧾 Logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - db-service - %(levelname)s - %(message)s")
logger = logging.getLogger("db-service")

# 🛠 PostgreSQL
def init_postgres():
    while True:
        try:
            conn = psycopg2.connect(
                host=POSTGRES_HOST,
                database=POSTGRES_DB,
                user=POSTGRES_USER,
                password=POSTGRES_PASSWORD
            )
            cur = conn.cursor()
            cur.execute("""
                CREATE TABLE IF NOT EXISTS logins (
                    id SERIAL PRIMARY KEY,
                    username TEXT UNIQUE,
                    login_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()
            cur.close()
            conn.close()
            logger.info("✅ PostgreSQL ready.")
            break
        except Exception as e:
            logger.warning(f"❌ PostgreSQL not ready: {e}")
            time.sleep(3)

# 🧠 Redis
def init_redis():
    while True:
        try:
            r = redis.Redis(host=REDIS_HOST, port=6379)
            r.set("health_check", "ok", ex=60)
            logger.info("✅ Redis ready.")
            break
        except Exception as e:
            logger.warning(f"❌ Redis not ready: {e}")
            time.sleep(3)

# 📨 RabbitMQ consumer
def callback(ch, method, properties, body):
    logger.info(f"📥 Received: {body}")
    data = json.loads(body)
    username = data.get("username")

    try:
        conn = psycopg2.connect(
            host=POSTGRES_HOST,
            database=POSTGRES_DB,
            user=POSTGRES_USER,
            password=POSTGRES_PASSWORD
        )
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO logins (username) VALUES (%s) ON CONFLICT (username) DO NOTHING", (username,)
        )
        conn.commit()
        cur.close()
        conn.close()

        r = redis.Redis(host=REDIS_HOST, port=6379)
        r.set(f"session:{username}", "active", ex=3600)

        logger.info(f"✅ Login stored: {username}")
    except Exception as e:
        logger.error(f"❌ Error processing {username}: {e}")

def start_consumer():
    def _run():
        while True:
            try:
                credentials = pika.PlainCredentials(RABBITMQ_USER, RABBITMQ_PASSWORD)
                connection = pika.BlockingConnection(
                    pika.ConnectionParameters(host=RABBITMQ_HOST, credentials=credentials)
                )
                channel = connection.channel()
                channel.queue_declare(queue=RABBITMQ_QUEUE, durable=True)
                channel.basic_qos(prefetch_count=1)
                channel.basic_consume(queue=RABBITMQ_QUEUE, on_message_callback=callback, auto_ack=True)
                logger.info("✅ Waiting for messages...")
                channel.start_consuming()
            except Exception as e:
                logger.error(f"❌ RabbitMQ connection failed: {e}")
                time.sleep(5)

    threading.Thread(target=_run, daemon=True).start()

@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"}), 200

if __name__ == "__main__":
    logger.info("🚀 Starting db-service...")
    init_postgres()
    init_redis()
    start_consumer()
    app.run(host="0.0.0.0", port=5000)
