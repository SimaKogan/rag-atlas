"""Kafka consumer: documents.ingest -> chunk -> embed -> store.
Offsets are committed only after processing; failures go to a dead-letter topic."""
import json
import logging

from confluent_kafka import Consumer, Producer

from .config import get_settings
from .rag import get_rag

log = logging.getLogger("worker")


def run() -> None:
    s, rag = get_settings(), get_rag()
    conf = {"bootstrap.servers": s.kafka_bootstrap}
    consumer = Consumer({**conf, "group.id": "rag-ingest", "enable.auto.commit": False,
                         "auto.offset.reset": "earliest"})
    dlq = Producer(conf)
    consumer.subscribe([s.kafka_topic])
    log.info("listening on %s", s.kafka_topic)
    while True:
        msg = consumer.poll(1.0)
        if msg is None:
            continue
        if msg.error():
            log.error("kafka: %s", msg.error())
            continue
        try:
            doc = json.loads(msg.value())
            log.info("ingested %s (%d chunks)", doc["doc_id"], rag.ingest(doc["doc_id"], doc["text"]))
        except Exception:
            log.exception("failed, sending to DLQ")
            dlq.produce(s.kafka_topic + ".dlq", msg.value())
            dlq.flush(5)
        consumer.commit(msg)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run()
