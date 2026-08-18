import json
import logging

from character_studio_backend.logging_config import JsonLogFormatter


def test_structured_log_formatter_emits_event_fields() -> None:
    record = logging.LogRecord("character_studio.test", logging.INFO, __file__, 1, "ignored", (), None)
    record.event_name = "job_status_changed"
    record.event_fields = {"job_id": "job-1", "status": "complete", "progress": 100}

    payload = json.loads(JsonLogFormatter().format(record))

    assert payload["event"] == "job_status_changed"
    assert payload["job_id"] == "job-1"
    assert payload["status"] == "complete"
    assert payload["progress"] == 100