import json
import logging

import pytest
import structlog

from modelbench.core.logging import configure_logging


def test_configure_logging_emits_json_records(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(log_level="INFO", json_logs=True)

    structlog.get_logger("modelbench.tests.logging").info("test.event", answer=42)

    record = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert record["event"] == "test.event"
    assert record["answer"] == 42
    assert record["level"] == "info"
    assert record["logger"] == "modelbench.tests.logging"
    assert "timestamp" in record


def test_configure_logging_uses_console_output_when_json_is_disabled(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging(log_level="INFO", json_logs=False)

    structlog.get_logger("modelbench.tests.console").info("console.event", answer=42)

    output = capsys.readouterr().out.strip()
    assert "console.event" in output
    assert "answer=42" in output
    with pytest.raises(json.JSONDecodeError):
        json.loads(output)


def test_configure_logging_respects_log_level(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(log_level="WARNING", json_logs=True)
    logger = structlog.get_logger("modelbench.tests.levels")

    logger.debug("debug.event")
    logger.info("info.event")
    logger.warning("warning.event")

    output = capsys.readouterr().out
    assert "debug.event" not in output
    assert "info.event" not in output
    assert "warning.event" in output


def test_configure_logging_replaces_existing_root_handlers() -> None:
    configure_logging(log_level="INFO", json_logs=True)
    configure_logging(log_level="INFO", json_logs=True)

    assert len(logging.getLogger().handlers) == 1
