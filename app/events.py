import json

from .config import Settings


def publish(s: Settings, payload: dict, topic: str | None = None) -> None:
    from confluent_kafka import Producer

    p = Producer({"bootstrap.servers": s.kafka_bootstrap})
    p.produce(topic or s.kafka_topic, json.dumps(payload).encode())
    if p.flush(5):
        raise RuntimeError("Kafka publish timed out")
