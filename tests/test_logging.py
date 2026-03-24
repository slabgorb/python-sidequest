"""Tests for logging cleanup and source labeling (story 19-7).

Verifies:
1. No duplicate FileHandler after multiple setup_logging() calls
2. All modules use logging.getLogger(__name__), not string literals
3. Log format includes bracketed source name [sidequest.orchestrator]
4. Test logging doesn't write to production discord.log
5. Log levels are appropriate (DEBUG internal, INFO user-facing, ERROR exceptions)
"""

import ast
import logging
from pathlib import Path


SIDEQUEST_ROOT = Path(__file__).parent.parent / "sidequest"


# ---------------------------------------------------------------------------
# 1. No duplicate FileHandler after multiple setup_logging() calls
# ---------------------------------------------------------------------------


class TestNoDuplicateHandlers:
    """Calling setup_logging() multiple times must not add extra FileHandlers."""

    def test_setup_logging_idempotent(self):
        """After two calls to setup_logging, only one FileHandler should exist."""
        from sidequest.logging_config import setup_logging

        # Reset to a clean state
        sq = logging.getLogger("sidequest")
        original_handlers = list(sq.handlers)
        try:
            sq.handlers.clear()
            setup_logging()
            setup_logging()
            file_handlers = [
                h for h in sq.handlers if isinstance(h, logging.FileHandler)
            ]
            assert len(file_handlers) <= 1, (
                f"Expected at most 1 FileHandler, got {len(file_handlers)}"
            )
        finally:
            sq.handlers = original_handlers

    def test_setup_logging_returns_logger(self):
        """setup_logging() should return the configured logger."""
        from sidequest.logging_config import setup_logging

        result = setup_logging()
        assert isinstance(result, logging.Logger)


# ---------------------------------------------------------------------------
# 2. All modules use logging.getLogger(__name__)
# ---------------------------------------------------------------------------


def _find_python_files():
    """Yield all .py files under sidequest/."""
    return sorted(SIDEQUEST_ROOT.rglob("*.py"))


def _extract_getlogger_calls(filepath: Path) -> list[tuple[int, str]]:
    """Return (line_number, argument_string) for each getLogger call."""
    source = filepath.read_text()
    try:
        tree = ast.parse(source, filename=str(filepath))
    except SyntaxError:
        return []

    results = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        # Match logging.getLogger(...)
        func = node.func
        if isinstance(func, ast.Attribute) and func.attr == "getLogger":
            if node.args:
                arg = node.args[0]
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    results.append((node.lineno, arg.value))
    return results


class TestLoggerNames:
    """Every module must use logging.getLogger(__name__), not string literals."""

    # Known exceptions: third-party logger names used to suppress warnings
    _ALLOWED_LITERAL_LOGGERS = {"transformers"}

    def test_no_string_literal_logger_names(self):
        """No module should pass a string literal to getLogger()
        (except third-party logger suppression)."""
        violations = []
        for pyfile in _find_python_files():
            rel = pyfile.relative_to(SIDEQUEST_ROOT.parent)
            for lineno, literal in _extract_getlogger_calls(pyfile):
                if literal in self._ALLOWED_LITERAL_LOGGERS:
                    continue
                violations.append(f"  {rel}:{lineno} — getLogger({literal!r})")

        assert violations == [], (
            "Modules using string-literal logger names "
            "(should use __name__):\n" + "\n".join(violations)
        )


# ---------------------------------------------------------------------------
# 3. Log format includes bracketed source name
# ---------------------------------------------------------------------------


class TestLogFormat:
    """Log formatter must include a bracketed logger name like [sidequest.foo]."""

    def test_format_contains_bracketed_name(self):
        """The default log format should render [logger_name] in output."""
        from sidequest.logging_config import LOG_FORMAT

        # The format string should contain [%(name)s]
        assert "[%(name)s]" in LOG_FORMAT, (
            f"LOG_FORMAT missing bracketed name: {LOG_FORMAT!r}"
        )

    def test_formatted_output_has_brackets(self):
        """Formatting a record should produce output with [source.module]."""
        from sidequest.logging_config import LOG_FORMAT

        formatter = logging.Formatter(LOG_FORMAT)
        record = logging.LogRecord(
            name="sidequest.orchestrator",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="test message",
            args=(),
            exc_info=None,
        )
        output = formatter.format(record)
        assert "[sidequest.orchestrator]" in output, (
            f"Formatted output missing bracketed source: {output!r}"
        )


# ---------------------------------------------------------------------------
# 4. Test logging doesn't write to production discord.log
# ---------------------------------------------------------------------------


class TestTestIsolation:
    """Test runs must not pollute production log files."""

    def test_no_discord_log_handler_during_tests(self):
        """The 'sidequest' logger should not have a FileHandler pointing at
        discord.log when running under pytest."""
        from sidequest.logging_config import setup_logging

        sq = logging.getLogger("sidequest")
        original_handlers = list(sq.handlers)
        try:
            sq.handlers.clear()
            # setup_logging should detect test environment and skip file handler
            setup_logging()
            for h in sq.handlers:
                if isinstance(h, logging.FileHandler):
                    assert "discord.log" not in str(h.baseFilename), (
                        f"FileHandler writing to discord.log during tests: "
                        f"{h.baseFilename}"
                    )
        finally:
            sq.handlers = original_handlers

    def test_conftest_disables_file_logging(self):
        """A conftest fixture or setup_logging flag should prevent file output."""
        from sidequest.logging_config import setup_logging

        sq = logging.getLogger("sidequest")
        original_handlers = list(sq.handlers)
        try:
            sq.handlers.clear()
            setup_logging(testing=True)
            file_handlers = [
                h for h in sq.handlers if isinstance(h, logging.FileHandler)
            ]
            assert file_handlers == [], (
                "setup_logging(testing=True) should not attach any FileHandler"
            )
        finally:
            sq.handlers = original_handlers


# ---------------------------------------------------------------------------
# 5. Log levels are appropriate
# ---------------------------------------------------------------------------


class TestLogLevels:
    """Log levels should follow project conventions."""

    def test_root_sidequest_logger_level(self):
        """The sidequest root logger should default to DEBUG to allow filtering."""
        from sidequest.logging_config import setup_logging

        sq = logging.getLogger("sidequest")
        original_handlers = list(sq.handlers)
        original_level = sq.level
        try:
            sq.handlers.clear()
            setup_logging(testing=True)
            # Root logger should be set to DEBUG; handlers do the filtering
            assert sq.level == logging.DEBUG, (
                f"Expected sidequest logger level DEBUG, got "
                f"{logging.getLevelName(sq.level)}"
            )
        finally:
            sq.handlers = original_handlers
            sq.level = original_level

    def test_file_handler_level_is_info_or_above(self):
        """Production file handler captures INFO+ for operational visibility."""
        from sidequest.logging_config import setup_logging

        sq = logging.getLogger("sidequest")
        original_handlers = list(sq.handlers)
        try:
            sq.handlers.clear()
            setup_logging()
            for h in sq.handlers:
                if isinstance(h, logging.FileHandler):
                    assert h.level >= logging.INFO, (
                        f"FileHandler level should be INFO+, "
                        f"got {logging.getLevelName(h.level)}"
                    )
        finally:
            sq.handlers = original_handlers
