"""Console log that never holds up a request.

In the classic Windows console (conhost, the window of ``starten.cmd`` on Windows 10), a click
into the window starts a selection («QuickEdit»). Until the selection ends, every write to the
window waits. That included the log line the middleware writes after each request, on the
thread of the event loop, so the whole gateway stood still and the console in the browser
stopped loading.

``queue_console_log`` therefore puts the plain stream handlers of a logger (in the gateway: the
one from ``logging.basicConfig`` on the root logger) behind a queue. A logging call only puts the
record into the queue; a thread of its own writes it to the stream. A selection then holds only
the output in the window, and the lines appear once it ends. Format and order of the lines stay
as before: the queue handler formats nothing but the message, the moved handler formats the
line as it did. The copy that waits in the queue keeps only the attributes every log record has,
no extra field: the console format uses none, and a field such as the HTTP method of
``request_done`` is chosen by the client, so it would decide how much a waiting record takes.

For the root logger, Python warnings take the same way while the queue is active, as ADR-019 E4
Nr. 4 and LR-08 require of the exception bridge: one record ``python_warning`` on the logger
``py.warnings`` with the qualified warning class as field ``exc_type``; text, file path, line
number and source line of the warning are dropped. Only Python's own ``warnings.showwarning``,
which would write the whole warning to the window itself, is replaced; a hook installed on
purpose before stays in place. ``ConsoleQueue.close`` puts Python's hook back once it has written
the pending lines, and only where ``log_warning`` is still installed: a hook installed while the
queue was active stays in place as well.

The queue holds at most ``MAX_PENDING`` records. Beyond that, new records are dropped and
counted. Once there is room for the report and the next record, a record
``console_lines_dropped`` with the field ``count`` reports how many, so a window that writes
more slowly than records arrive still gets the real lines first; ``ConsoleQueue.close`` reports
drops that were not reported yet. Like every log event of the gateway, the line shows the event
name; the number is only in the field.

``queue_console_log`` and ``ConsoleQueue.close`` attach the new handlers before they remove the
old ones, so a record logged at that moment can appear twice, but none is lost. ``close`` then
writes what is still pending. Once the listener has stopped, the queue handler writes late
records itself, for example from another thread that took it before ``close`` removed it.
``close`` waits as long as the window holds the output.

Only the standard library: ``gateway.main`` imports this module before the web stack (INV-20).
"""

from __future__ import annotations

import logging
import logging.handlers
import queue
import re
import threading
import warnings
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from typing import TextIO

#: Records waiting for the stream at most. Measured with records shaped like ``request_done``, a
#: record takes about 600 bytes in the queue, whatever the client sent (extra fields are left out,
#: see ``_BoundedQueueHandler.prepare``): a full queue holds about 6 MB, and the process grows by
#: about 7 MB, however long a selection holds the window.
MAX_PENDING: Final = 10_000
#: Log event once records were dropped because the queue was full (field ``count``).
CONSOLE_LINES_DROPPED: Final = "console_lines_dropped"
#: Log event for a Python warning while the queue is active (field ``exc_type``, LR-08).
PYTHON_WARNING: Final = "python_warning"
#: Attributes that every log record has, and ``message``, which ``QueueHandler.prepare`` sets.
#: The copy that waits in the queue keeps only these.
KEPT_ATTRIBUTES: Final = frozenset(vars(logging.makeLogRecord({}))) | {"message"}
#: Field F24 of the log rules (``exc_type``): a qualified class name.
_EXC_TYPE: Final = re.compile(r"[A-Za-z_][A-Za-z0-9_.]{0,119}")
#: Python's own ``warnings.showwarning``, which writes the whole warning to stderr. ``gateway.main``
#: imports this module before anything could replace it.
_PYTHON_SHOWWARNING: Final = warnings.showwarning

logger = logging.getLogger("gateway.platform.console_log")
warnings_logger = logging.getLogger("py.warnings")


class _BoundedQueueHandler(logging.handlers.QueueHandler):
    """Puts records into the queue without ever waiting; counts the records that do not fit.

    After ``finish``, it writes each record to the moved handlers itself.
    """

    def __init__(
        self, records: queue.SimpleQueue[logging.LogRecord | None], max_pending: int
    ) -> None:
        super().__init__(records)
        self._records = records
        self._max_pending = max_pending
        self._direct: tuple[logging.Handler, ...] | None = None
        self.dropped = 0

    def prepare(self, record: logging.LogRecord) -> logging.LogRecord:
        """The copy for the queue: message formatted as before, without extra fields."""
        prepared = super().prepare(record)
        return logging.makeLogRecord(
            {key: value for key, value in vars(prepared).items() if key in KEPT_ATTRIBUTES}
        )

    def enqueue(self, record: logging.LogRecord) -> None:
        # Runs under the handler lock (logging.Handler.handle): one record at a time. qsize may
        # lag behind the listener, which only ever makes the queue shorter.
        if self._direct is not None:
            _write(self._direct, record)
            return
        # The report only once the record fits behind it, so that real lines go first.
        if self.dropped and self._records.qsize() < self._max_pending - 1:
            self._records.put_nowait(dropped_record(self.dropped))
            self.dropped = 0
        if self._records.qsize() < self._max_pending:
            self._records.put_nowait(record)
        else:
            self.dropped += 1

    def finish(self, handlers: tuple[logging.Handler, ...]) -> None:
        """Write what is left in the queue to ``handlers``, then report unreported drops.

        Call it only once the listener has stopped. Under the handler lock, so no record can
        enter the queue afterwards: from here on, ``enqueue`` writes to ``handlers`` itself.
        """
        self.acquire()
        try:
            self._direct = handlers
            while True:
                try:
                    record = self._records.get_nowait()
                except queue.Empty:
                    break
                # The end mark of the listener is still here if its thread ended before it.
                if record is not None:
                    _write(handlers, record)
            if self.dropped:
                _write(handlers, dropped_record(self.dropped))
                self.dropped = 0
        finally:
            self.release()


def _write(handlers: tuple[logging.Handler, ...], record: logging.LogRecord) -> None:
    """Hand ``record`` to ``handlers`` as the listener does (``respect_handler_level``)."""
    for handler in handlers:
        if record.levelno >= handler.level:
            handler.handle(record)


def dropped_record(count: int) -> logging.LogRecord:
    """The record that reports ``count`` dropped records (level WARNING)."""
    return logger.makeRecord(
        logger.name,
        logging.WARNING,
        __file__,
        0,
        CONSOLE_LINES_DROPPED,
        (),
        None,
        extra={"count": count},
    )


def log_warning(  # noqa: PLR0917 - the signature of warnings.showwarning
    message: Warning | str,
    category: type[Warning],
    filename: str,
    lineno: int,
    file: TextIO | None = None,
    line: str | None = None,
) -> None:
    """``warnings.showwarning`` while the queue is active: logs the warning class, nothing else.

    Text, file path, line number and source line of the warning are dropped (LR-08), also when
    the caller names a file to write to.
    """
    name = f"{getattr(category, '__module__', '')}.{getattr(category, '__qualname__', '')}"
    extra = {"exc_type": name} if _EXC_TYPE.fullmatch(name) else None
    warnings_logger.warning(PYTHON_WARNING, extra=extra)


@dataclass(frozen=True, slots=True)
class ConsoleQueue:
    """The handlers behind the queue; ``close`` puts them back."""

    target: logging.Logger
    moved: tuple[logging.Handler, ...]
    handler: _BoundedQueueHandler
    listener: logging.handlers.QueueListener
    takes_warnings: bool
    closed: threading.Event = field(default_factory=threading.Event, repr=False, compare=False)

    def close(self) -> None:
        """Put the handlers back, write what is still pending and report unreported drops.

        A further call does nothing.
        """
        if self.closed.is_set():
            return
        self.closed.set()
        for moved in self.moved:
            self.target.addHandler(moved)
        self.target.removeHandler(self.handler)
        # Writes every record that entered the queue before the listener's end mark; waits while
        # a selection holds the window.
        self.listener.stop()
        # A thread that took the queue handler before the removal above can still put a record
        # into the queue, behind the end mark.
        self.handler.finish(self.moved)
        # Python's hook only now: a warning while the lines above wait for the window is still
        # logged by its class only. A hook installed while the queue was active stays.
        if self.takes_warnings and warnings.showwarning is log_warning:
            warnings.showwarning = _PYTHON_SHOWWARNING


def queue_console_log(
    target: logging.Logger | None = None, *, max_pending: int = MAX_PENDING
) -> ConsoleQueue | None:
    """Put the plain stream handlers of ``target`` (default: root) behind a queue.

    Only handlers of exactly the type ``logging.StreamHandler`` move, as ``logging.basicConfig``
    creates them; subclasses such as ``FileHandler`` or the capture handler of pytest stay where
    they are. Returns ``None`` and changes nothing if there is no such handler.
    """
    target = logging.getLogger() if target is None else target
    streams = tuple(
        handler for handler in target.handlers if type(handler) is logging.StreamHandler
    )
    if not streams:
        return None
    records: queue.SimpleQueue[logging.LogRecord | None] = queue.SimpleQueue()
    listener = logging.handlers.QueueListener(records, *streams, respect_handler_level=True)
    listener.start()
    handler = _BoundedQueueHandler(records, max_pending)
    # First the queue, then the direct handlers away: no record is lost in between.
    target.addHandler(handler)
    for stream in streams:
        target.removeHandler(stream)
    takes_warnings = target is logging.getLogger() and warnings.showwarning is _PYTHON_SHOWWARNING
    if takes_warnings:
        warnings.showwarning = log_warning
    return ConsoleQueue(target, streams, handler, listener, takes_warnings)
