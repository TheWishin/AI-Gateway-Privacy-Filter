"""Console log behind a queue: a held stream does not hold up the logging call.

A selection in the Windows console blocks every write to the window. ``GatedStream`` plays that
window: its ``write`` waits until the gate opens. Should a logging call ever write to the stream
itself again, the stream notes it instead of waiting, so the tests fail at once and not after the
gate timeout. Each test uses a logger of its own, so the root logger stays untouched, except in
the tests for warnings. pytest also attaches its capture handlers to a logger that does not
propagate; the tests therefore compare the handler list with the list before the queue, not with
a fixed list.
"""

from __future__ import annotations

import inspect
import io
import itertools
import logging
import queue
import re
import threading
import time
import warnings
from collections.abc import Iterator

import gateway.main
import pytest
from gateway.platform import console_log
from gateway.platform.console_log import CONSOLE_LINES_DROPPED, queue_console_log

FORMAT = "%(levelname)s %(name)s %(message)s"
#: Generous bound for calls that must not wait; a blocking call would wait the full gate timeout.
NO_WAIT_SECONDS = 2.0
GATE_TIMEOUT_SECONDS = 20.0

_names = itertools.count()


class GatedStream(io.StringIO):
    """A stream whose ``write`` waits until ``gate`` is set, like a console during a selection.

    The thread that creates the stream is the test, and with it the logging call. A write from
    that thread while the gate is closed does not wait; ``written_by_caller`` notes it.
    """

    def __init__(self) -> None:
        super().__init__()
        self.gate = threading.Event()
        self.writing = threading.Event()
        self.caller = threading.current_thread()
        self.written_by_caller = False

    def write(self, text: str) -> int:
        if threading.current_thread() is self.caller and not self.gate.is_set():
            self.written_by_caller = True
            return super().write(text)
        self.writing.set()
        if not self.gate.wait(GATE_TIMEOUT_SECONDS):
            raise TimeoutError("gate stayed closed")
        return super().write(text)


def wait_at_gate(stream: GatedStream) -> None:
    """The writer thread, not the logging call, waits at the closed gate."""
    assert not stream.written_by_caller, "the logging call wrote to the held stream itself"
    assert stream.writing.wait(GATE_TIMEOUT_SECONDS)


@pytest.fixture
def log() -> Iterator[logging.Logger]:
    """A logger of its own at INFO, without handlers, that does not propagate."""
    logger = logging.getLogger(f"tests.console_log.{next(_names)}")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    yield logger
    for handler in list(logger.handlers):
        logger.removeHandler(handler)


def stream_handler(stream: io.StringIO, fmt: str = FORMAT) -> logging.StreamHandler[io.StringIO]:
    handler = logging.StreamHandler(stream)
    handler.setFormatter(logging.Formatter(fmt, defaults={"count": "-"}))
    return handler


class RecordingHandler(logging.Handler):
    """Keeps the records as the logging call made them; not a plain ``StreamHandler``."""

    def __init__(self) -> None:
        super().__init__()
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


class RecordingFormatter(logging.Formatter):
    """Formats as usual and keeps each record it formatted, the copy from the queue."""

    def __init__(self, fmt: str) -> None:
        super().__init__(fmt)
        self.records: list[logging.LogRecord] = []

    def format(self, record: logging.LogRecord) -> str:
        self.records.append(record)
        return super().format(record)


#: Attributes every log record has; anything else came in through ``extra``.
STANDARD_ATTRIBUTES = frozenset(vars(logging.makeLogRecord({}))) | {"message", "asctime"}


def extra_fields(record: logging.LogRecord) -> dict[str, object]:
    return {key: value for key, value in vars(record).items() if key not in STANDARD_ATTRIBUTES}


class PermitStream(io.StringIO):
    """A window that writes one line per permit, like one that writes more slowly than needed."""

    def __init__(self) -> None:
        super().__init__()
        self.permits = threading.Semaphore(0)
        self.attempts = 0
        self.attempted = threading.Condition()

    def write(self, text: str) -> int:
        with self.attempted:
            self.attempts += 1
            self.attempted.notify_all()
        if not self.permits.acquire(timeout=GATE_TIMEOUT_SECONDS):
            raise TimeoutError("no permit to write")
        return super().write(text)

    def wait_for_attempts(self, count: int) -> None:
        with self.attempted:
            assert self.attempted.wait_for(lambda: self.attempts >= count, GATE_TIMEOUT_SECONDS)


def wait_for_lines(stream: io.StringIO, count: int) -> None:
    deadline = time.monotonic() + GATE_TIMEOUT_SECONDS
    while stream.getvalue().count("\n") < count and time.monotonic() < deadline:
        time.sleep(0.01)
    assert stream.getvalue().count("\n") >= count


def test_logging_call_does_not_wait_for_a_held_stream(log: logging.Logger) -> None:
    stream = GatedStream()
    direct = stream_handler(stream)
    log.addHandler(direct)
    before = list(log.handlers)
    console = queue_console_log(log)
    assert console is not None
    assert direct not in log.handlers
    try:
        log.info("first")
        wait_at_gate(stream)
        started = time.monotonic()
        for number in range(100):
            log.info("line %d", number)
        assert time.monotonic() - started < NO_WAIT_SECONDS
        assert not stream.written_by_caller
        assert stream.getvalue() == ""
    finally:
        stream.gate.set()
        console.close()
    expected = [f"INFO {log.name} first"] + [f"INFO {log.name} line {n}" for n in range(100)]
    assert stream.getvalue().splitlines() == expected
    assert log.handlers == before


def test_lines_look_exactly_as_without_the_queue(log: logging.Logger) -> None:
    fmt = "%(asctime)s %(levelname)s %(name)s %(message)s"
    queued, reference = io.StringIO(), io.StringIO()
    log.addHandler(stream_handler(queued, fmt))
    other = logging.getLogger(f"{log.name}.reference")
    other.propagate = False
    other.addHandler(stream_handler(reference, fmt))
    records = []
    try:
        error = ValueError("synthetic failure")
        try:
            raise error
        except ValueError:
            records.append(
                log.makeRecord(log.name, logging.ERROR, __file__, 1, "failed %s", ("x",), None)
            )
            records[-1].exc_info = (ValueError, error, error.__traceback__)
        records.append(log.makeRecord(log.name, logging.INFO, __file__, 2, "done", (), None))
        console = queue_console_log(log)
        assert console is not None
        for record in records:
            log.handle(record)
        console.close()
        for record in records:
            other.handle(record)
    finally:
        for handler in list(other.handlers):
            other.removeHandler(handler)
    assert "Traceback (most recent call last)" in reference.getvalue()
    assert queued.getvalue() == reference.getvalue()


def test_records_beyond_the_limit_are_dropped_and_reported(log: logging.Logger) -> None:
    stream = GatedStream()
    log.addHandler(stream_handler(stream, "%(levelname)s %(message)s %(count)s"))
    console = queue_console_log(log, max_pending=3)
    assert console is not None
    try:
        log.info("r1")
        wait_at_gate(stream)  # r1 is out of the queue, at the gate
        for number in range(2, 11):
            log.info("r%d", number)  # r2 to r4 fit, r5 to r10 are dropped
        assert console.handler.dropped == 6
        stream.gate.set()
        deadline = time.monotonic() + GATE_TIMEOUT_SECONDS
        while stream.getvalue().count("\n") < 4 and time.monotonic() < deadline:
            time.sleep(0.01)
        log.info("after")
    finally:
        stream.gate.set()
        console.close()
    assert stream.getvalue().splitlines() == [
        "INFO r1 -",
        "INFO r2 -",
        "INFO r3 -",
        "INFO r4 -",
        f"WARNING {CONSOLE_LINES_DROPPED} 6",
        "INFO after -",
    ]


def test_close_reports_drops_that_were_not_reported_yet(log: logging.Logger) -> None:
    stream = GatedStream()
    log.addHandler(stream_handler(stream, "%(levelname)s %(message)s %(count)s"))
    console = queue_console_log(log, max_pending=1)
    assert console is not None
    try:
        log.info("r1")
        wait_at_gate(stream)
        log.info("r2")  # fits
        log.info("r3")  # dropped
        log.info("r4")  # dropped
    finally:
        stream.gate.set()
        console.close()
    assert stream.getvalue().splitlines() == [
        "INFO r1 -",
        "INFO r2 -",
        f"WARNING {CONSOLE_LINES_DROPPED} 2",
    ]
    assert console.handler.dropped == 0


def test_a_slow_window_gets_the_real_lines_before_the_report(log: logging.Logger) -> None:
    """With one free place, the next record goes in; the report waits until both fit."""
    stream = PermitStream()
    log.addHandler(stream_handler(stream, "%(levelname)s %(message)s %(count)s"))
    console = queue_console_log(log, max_pending=3)
    assert console is not None
    try:
        log.info("r1")
        stream.wait_for_attempts(1)  # r1 is out of the queue, at the window
        for number in range(2, 7):
            log.info("r%d", number)  # r2 to r4 fit, r5 and r6 are dropped
        assert console.handler.dropped == 2
        stream.permits.release()  # r1 is written, r2 leaves the queue and waits at the window
        stream.wait_for_attempts(2)
        log.info("r7")  # one free place: r7 goes in, the report waits
        log.info("r8")  # full again: dropped
        assert console.handler.dropped == 3
        stream.permits.release(100)
        wait_for_lines(stream, 5)  # r1 to r4 and r7: the queue is empty
        log.info("after")
    finally:
        stream.permits.release(100)
        console.close()
    assert stream.getvalue().splitlines() == [
        "INFO r1 -",
        "INFO r2 -",
        "INFO r3 -",
        "INFO r4 -",
        "INFO r7 -",
        f"WARNING {CONSOLE_LINES_DROPPED} 3",
        "INFO after -",
    ]


def test_close_skips_the_end_mark_of_a_listener_that_has_ended(log: logging.Logger) -> None:
    """If the listener thread ended early, its end mark is still in the queue at ``close``."""
    stream = GatedStream()
    log.addHandler(stream_handler(stream, "%(levelname)s %(message)s %(count)s"))
    console = queue_console_log(log, max_pending=3)
    assert console is not None
    try:
        log.info("r1")
        wait_at_gate(stream)  # r1 is out of the queue, at the gate
        console.listener.enqueue_sentinel()  # the listener thread ends right after r1
        log.info("r2")  # r2 and r3 wait behind that end mark, nobody takes them
        log.info("r3")
        log.info("r4")  # dropped: the end mark takes a place
    finally:
        stream.gate.set()
        console.close()  # puts a second end mark behind r3
    assert stream.getvalue().splitlines() == [
        "INFO r1 -",
        "INFO r2 -",
        "INFO r3 -",
        f"WARNING {CONSOLE_LINES_DROPPED} 1",
    ]


def test_the_queue_keeps_no_extra_fields(log: logging.Logger) -> None:
    """A field chosen by the client, here a long HTTP method, does not wait in the queue."""
    stream = io.StringIO()
    formatter = RecordingFormatter(FORMAT)
    direct = logging.StreamHandler(stream)
    direct.setFormatter(formatter)
    log.addHandler(direct)
    console = queue_console_log(log)
    assert console is not None
    try:
        log.info("request_done", extra={"method": "X" * 15_000, "request_id": "synthetic"})
    finally:
        console.close()
    assert stream.getvalue() == f"INFO {log.name} request_done\n"
    [record] = formatter.records
    assert extra_fields(record) == {}


def test_the_gateway_console_format_uses_no_extra_field() -> None:
    """The queue keeps no extra field, so the console format of ``gateway.main`` uses none."""
    formats = re.findall(r'format="([^"]*)"', inspect.getsource(gateway.main.run))
    assert formats, "no console format found in gateway.main.run"
    for fmt in formats:
        used = set(re.findall(r"%\((\w+)\)", fmt))
        assert used
        assert used <= console_log.KEPT_ATTRIBUTES | {"asctime"}


class SwitchingLogger(logging.Logger):
    """Logs a record around every change of its handlers, as another thread could at any time."""

    armed = False

    def addHandler(self, hdlr: logging.Handler) -> None:
        if self.armed:
            self.info("before adding %s", type(hdlr).__name__)
        super().addHandler(hdlr)

    def removeHandler(self, hdlr: logging.Handler) -> None:
        super().removeHandler(hdlr)
        if self.armed:
            self.info("after removing %s", type(hdlr).__name__)


def test_no_record_is_lost_while_the_handlers_change() -> None:
    log = SwitchingLogger(f"tests.console_log.{next(_names)}")
    log.setLevel(logging.INFO)
    log.propagate = False
    stream = io.StringIO()
    log.addHandler(stream_handler(stream, "%(message)s"))
    log.armed = True
    console = queue_console_log(log)
    assert console is not None
    console.close()
    log.armed = False
    assert set(stream.getvalue().splitlines()) >= {
        "before adding _BoundedQueueHandler",
        "after removing StreamHandler",
        "before adding StreamHandler",
        "after removing _BoundedQueueHandler",
    }


def test_records_that_reach_the_queue_handler_during_close_are_written(
    log: logging.Logger, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Another thread can still hold the queue handler, also after the listener stopped."""
    stream = io.StringIO()
    log.addHandler(stream_handler(stream))
    console = queue_console_log(log)
    assert console is not None
    held = console.handler  # what the other thread took before close() removed it
    stop = console.listener.stop

    def stop_and_log_behind_the_end_mark() -> None:
        stop()
        held.handle(log.makeRecord(log.name, logging.INFO, __file__, 1, "behind", (), None))

    monkeypatch.setattr(console.listener, "stop", stop_and_log_behind_the_end_mark)
    log.info("before")
    console.close()
    # From another thread: the thread that ran close() would not notice a handler lock that
    # finish() never released (it is reentrant).
    after = log.makeRecord(log.name, logging.INFO, __file__, 2, "after", (), None)
    other = threading.Thread(target=held.handle, args=(after,), daemon=True)
    other.start()
    other.join(GATE_TIMEOUT_SECONDS)
    assert not other.is_alive(), "the late record waits for the handler lock"
    assert stream.getvalue().splitlines() == [
        f"INFO {log.name} before",
        f"INFO {log.name} behind",
        f"INFO {log.name} after",
    ]


class PausingQueue:
    """Stands in for the queue of the queue handler; ``producer`` pauses in its first ``qsize``.

    By then the producer holds the handler lock and is inside ``enqueue``, just before its record
    goes into the queue.
    """

    def __init__(self, records: queue.SimpleQueue[logging.LogRecord]) -> None:
        self._records = records
        self.producer: threading.Thread | None = None
        self.inside = threading.Event()
        self.go_on = threading.Event()

    def qsize(self) -> int:
        if threading.current_thread() is self.producer and not self.inside.is_set():
            self.inside.set()
            assert self.go_on.wait(GATE_TIMEOUT_SECONDS)
        return self._records.qsize()

    def put_nowait(self, record: logging.LogRecord) -> None:
        self._records.put_nowait(record)

    def get_nowait(self) -> logging.LogRecord:
        return self._records.get_nowait()


def test_close_writes_a_record_that_another_thread_is_just_queueing(
    log: logging.Logger, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``finish`` takes the handler lock, so it waits for a record on its way into the queue."""
    stream = io.StringIO()
    log.addHandler(stream_handler(stream))
    console = queue_console_log(log)
    assert console is not None
    handler = console.handler
    records = PausingQueue(handler._records)
    monkeypatch.setattr(handler, "_records", records)
    asked_for_lock = threading.Event()
    acquire = handler.acquire

    def acquire_and_tell() -> None:
        asked_for_lock.set()
        acquire()

    def close_and_tell() -> None:
        console.close()
        asked_for_lock.set()  # also when close() returned without asking for the lock

    producer = threading.Thread(target=log.info, args=("from another thread during close",))
    records.producer = producer
    closing = threading.Thread(target=close_and_tell)
    producer.start()
    try:
        assert records.inside.wait(GATE_TIMEOUT_SECONDS)
        monkeypatch.setattr(handler, "acquire", acquire_and_tell)
        closing.start()
        assert asked_for_lock.wait(GATE_TIMEOUT_SECONDS)
    finally:
        records.go_on.set()
        producer.join(GATE_TIMEOUT_SECONDS)
        if closing.ident is None:
            console.close()
        else:
            closing.join(GATE_TIMEOUT_SECONDS)
    assert not producer.is_alive()
    assert not closing.is_alive()
    assert stream.getvalue().splitlines() == [f"INFO {log.name} from another thread during close"]


def test_a_record_right_after_finish_releases_the_lock_is_written(
    log: logging.Logger, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``finish`` switches to direct writes before it releases the handler lock."""
    stream = io.StringIO()
    log.addHandler(stream_handler(stream))
    console = queue_console_log(log)
    assert console is not None
    handler = console.handler
    release = handler.release
    logged: list[threading.Thread] = []

    def release_then_log() -> None:
        release()
        if not logged:  # the first release after the switch is the one of finish()
            record = log.makeRecord(log.name, logging.INFO, __file__, 1, "right after", (), None)
            other = threading.Thread(target=handler.handle, args=(record,), daemon=True)
            logged.append(other)
            other.start()
            other.join(GATE_TIMEOUT_SECONDS)

    monkeypatch.setattr(handler, "release", release_then_log)
    console.close()
    assert len(logged) == 1
    assert not logged[0].is_alive()
    assert stream.getvalue().splitlines() == [f"INFO {log.name} right after"]


def test_only_plain_stream_handlers_move(log: logging.Logger) -> None:
    class Collecting(logging.Handler):
        def __init__(self) -> None:
            super().__init__()
            self.messages: list[str] = []

        def emit(self, record: logging.LogRecord) -> None:
            self.messages.append(record.getMessage())

    class FileLike(logging.StreamHandler[io.StringIO]):
        """A subclass of ``StreamHandler``, like ``FileHandler``: it stays where it is."""

    collecting = Collecting()
    file_like_stream = io.StringIO()
    file_like = FileLike(file_like_stream)
    log.addHandler(collecting)
    log.addHandler(file_like)
    before = list(log.handlers)
    assert queue_console_log(log) is None
    assert log.handlers == before

    stream = io.StringIO()
    direct = stream_handler(stream)
    log.addHandler(direct)
    before = list(log.handlers)
    console = queue_console_log(log)
    assert console is not None
    assert collecting in log.handlers
    assert file_like in log.handlers
    assert direct not in log.handlers
    log.info("both")
    console.close()
    assert collecting.messages == ["both"]
    assert file_like_stream.getvalue() == "both\n"
    assert stream.getvalue() == f"INFO {log.name} both\n"
    assert log.handlers == before


def test_root_logger_logs_python_warnings_without_their_text() -> None:
    """While the queue is active, a warning is one record with its class only (LR-08)."""
    root = logging.getLogger()
    stream = io.StringIO()
    direct = stream_handler(stream, "%(levelname)s %(name)s %(message)s")
    recording = RecordingHandler()  # not a plain StreamHandler: it stays at the root logger
    root.addHandler(direct)
    root.addHandler(recording)
    showwarning = warnings.showwarning
    console = None
    try:
        console = queue_console_log()
        assert console is not None
        assert console.handler in root.handlers
        assert direct not in root.handlers
        assert warnings.showwarning is console_log.log_warning
        with warnings.catch_warnings():
            warnings.simplefilter("always")
            warnings.warn("synthetic warning text", UserWarning, stacklevel=1)
    finally:
        # Also when an assertion fails: the root logger and warnings stay as they were.
        if console is not None:
            console.close()
        root.removeHandler(direct)
        root.removeHandler(recording)
    assert console is not None
    warning_lines = [line for line in stream.getvalue().splitlines() if "py.warnings" in line]
    assert warning_lines == [f"WARNING py.warnings {console_log.PYTHON_WARNING}"]
    assert "synthetic warning text" not in stream.getvalue()
    assert "test_console_log" not in stream.getvalue()  # neither the file nor its source line
    [record] = [record for record in recording.records if record.name == "py.warnings"]
    assert record.getMessage() == console_log.PYTHON_WARNING
    assert extra_fields(record) == {"exc_type": "builtins.UserWarning"}
    assert console.handler not in root.handlers
    # close() puts Python's hook back, so warnings take their old way.
    assert warnings.showwarning is showwarning


class WarningHook:
    """A ``warnings.showwarning`` installed on purpose; keeps the class of each warning."""

    def __init__(self) -> None:
        self.seen: list[type[Warning]] = []

    def __call__(  # noqa: PLR0917 - the signature of warnings.showwarning
        self,
        message: Warning | str,
        category: type[Warning],
        filename: str,
        lineno: int,
        file: object = None,
        line: str | None = None,
    ) -> None:
        self.seen.append(category)


class SignalingHandler(RecordingHandler):
    """Keeps the records and notes when one from ``py.warnings`` arrives."""

    def __init__(self) -> None:
        super().__init__()
        self.warning_arrived = threading.Event()

    def emit(self, record: logging.LogRecord) -> None:
        super().emit(record)
        if record.name == "py.warnings":
            self.warning_arrived.set()


def test_a_warning_hook_installed_before_stays_in_place() -> None:
    """Only Python's own hook is replaced; a hook installed on purpose keeps the warnings."""
    root = logging.getLogger()
    stream = io.StringIO()
    direct = stream_handler(stream)
    root.addHandler(direct)
    own_hook = WarningHook()
    console = None
    with warnings.catch_warnings():
        warnings.showwarning = own_hook
        try:
            console = queue_console_log()
            assert console is not None
            assert not console.takes_warnings
            assert warnings.showwarning is own_hook
            warnings.simplefilter("always")
            warnings.warn("synthetic", UserWarning, stacklevel=1)
        finally:
            if console is not None:
                console.close()
            root.removeHandler(direct)
        assert warnings.showwarning is own_hook
    assert own_hook.seen == [UserWarning]
    assert "py.warnings" not in stream.getvalue()


def test_a_warning_hook_installed_while_the_queue_is_active_stays_in_place() -> None:
    """``close`` puts Python's hook back only in place of ``log_warning``, not of a later hook."""
    root = logging.getLogger()
    stream = io.StringIO()
    direct = stream_handler(stream)
    root.addHandler(direct)
    later_hook = WarningHook()
    console = None
    with warnings.catch_warnings():
        try:
            console = queue_console_log()
            assert console is not None
            assert console.takes_warnings
            warnings.showwarning = later_hook
            console.close()
            assert warnings.showwarning is later_hook
            warnings.simplefilter("always")
            warnings.warn("synthetic", UserWarning, stacklevel=1)
        finally:
            if console is not None:
                console.close()
            root.removeHandler(direct)
    assert later_hook.seen == [UserWarning]
    assert "py.warnings" not in stream.getvalue()


def test_a_queue_of_another_logger_leaves_the_warnings_alone(log: logging.Logger) -> None:
    """Only the queue of the root logger takes the warnings."""
    log.addHandler(stream_handler(io.StringIO()))
    with warnings.catch_warnings():
        showwarning = warnings.showwarning
        console = queue_console_log(log)
        assert console is not None
        try:
            assert not console.takes_warnings
            assert warnings.showwarning is showwarning
        finally:
            console.close()
        assert warnings.showwarning is showwarning


def test_a_warning_while_close_writes_the_pending_lines_is_logged_by_its_class() -> None:
    """Python's hook comes back only once ``close`` has written the lines that were pending.

    A warning from another thread while ``close`` waits for the window would otherwise reach
    Python's hook, which writes its text to the window.
    """
    root = logging.getLogger()
    stream = GatedStream()
    direct = stream_handler(stream)
    signaling = SignalingHandler()  # not a plain StreamHandler: it stays at the root logger
    root.addHandler(direct)
    root.addHandler(signaling)
    console = None
    threads: list[threading.Thread] = []
    with warnings.catch_warnings():
        warnings.simplefilter("always")
        showwarning = warnings.showwarning
        try:
            console = queue_console_log()
            assert console is not None
            assert console.takes_warnings
            records = console.listener.queue
            assert isinstance(records, queue.SimpleQueue)
            root.warning("pending")
            wait_at_gate(stream)
            closer = threading.Thread(target=console.close)
            threads.append(closer)
            closer.start()
            # close() has put the handlers back and the listener's end mark into the queue: it
            # waits for the window now.
            deadline = time.monotonic() + GATE_TIMEOUT_SECONDS
            while records.qsize() < 1 and time.monotonic() < deadline:
                time.sleep(0.01)
            assert records.qsize() == 1
            assert closer.is_alive()

            def warn() -> None:
                warnings.warn("synthetic warning text", UserWarning, stacklevel=1)

            warner = threading.Thread(target=warn)
            threads.append(warner)
            warner.start()
            # log_warning logs the warning and then waits for the window like close(); Python's
            # hook would return at once without a record.
            while not signaling.warning_arrived.wait(0.01) and warner.is_alive():
                pass
            assert signaling.warning_arrived.is_set()
        finally:
            stream.gate.set()
            for thread in threads:
                thread.join(GATE_TIMEOUT_SECONDS)
            if console is not None:
                console.close()
            root.removeHandler(direct)
            root.removeHandler(signaling)
        assert warnings.showwarning is showwarning
    assert not any(thread.is_alive() for thread in threads)
    lines = stream.getvalue().splitlines()
    assert lines == ["WARNING root pending", f"WARNING py.warnings {console_log.PYTHON_WARNING}"]
    [record] = [record for record in signaling.records if record.name == "py.warnings"]
    assert extra_fields(record) == {"exc_type": "builtins.UserWarning"}


def test_a_warning_with_a_file_of_its_own_is_logged_without_writing_to_it(
    log: logging.Logger, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    """``log_warning`` writes nothing to a file the caller names; the record has only the class.

    pytest records the warnings of every test, so Python's own hook writes nothing there. The test
    records them itself: a warning handed on to that hook shows up, as does any write to stderr.
    """
    recording = RecordingHandler()
    log.addHandler(recording)
    monkeypatch.setattr(console_log, "warnings_logger", log)
    file = io.StringIO()
    with warnings.catch_warnings(record=True) as shown:
        console_log.log_warning(
            "synthetic canary text",
            UserWarning,
            "canary_path.py",
            7,
            file=file,
            line="canary source line",
        )
    assert shown == []
    assert capfd.readouterr() == ("", "")
    assert file.getvalue() == ""
    [record] = recording.records
    assert record.getMessage() == console_log.PYTHON_WARNING
    assert extra_fields(record) == {"exc_type": "builtins.UserWarning"}
    assert "canary" not in repr(vars(record))


def test_a_warning_class_that_is_no_qualified_name_is_logged_without_it(
    log: logging.Logger, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``exc_type`` only takes a qualified class name (field F24); anything else is left out."""
    recording = RecordingHandler()
    log.addHandler(recording)
    monkeypatch.setattr(console_log, "warnings_logger", log)

    def local_class() -> type[Warning]:
        class Local(UserWarning):
            pass

        return Local

    console_log.log_warning("synthetic", local_class(), "synthetic.py", 1)
    console_log.log_warning("synthetic", DeprecationWarning, "synthetic.py", 2)
    assert [record.getMessage() for record in recording.records] == [
        console_log.PYTHON_WARNING,
        console_log.PYTHON_WARNING,
    ]
    assert [extra_fields(record) for record in recording.records] == [
        {},
        {"exc_type": "builtins.DeprecationWarning"},
    ]


def test_a_second_close_does_nothing(log: logging.Logger) -> None:
    """``gateway.main`` can close the queue twice: as PID 1 the end by the signal returns."""
    stream = io.StringIO()
    log.addHandler(stream_handler(stream))
    before = list(log.handlers)
    console = queue_console_log(log)
    assert console is not None
    log.info("before close")
    console.close()
    log.info("after close")
    console.close()
    assert log.handlers == before
    assert stream.getvalue().splitlines() == [
        f"INFO {log.name} before close",
        f"INFO {log.name} after close",
    ]


def test_limit_default() -> None:
    assert console_log.MAX_PENDING == 10_000
