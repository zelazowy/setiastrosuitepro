"""Wait for real asynchronous renders between the focused preview QA cases."""
import time

import pytest
from PyQt6.QtCore import QCoreApplication, QEvent, QSettings
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication


# Keep Qt alive after pytest releases its last fixture reference.
_session_app = None


@pytest.fixture(scope='session', autouse=True)
def qt_session(tmp_path_factory):
    """Keep one application alive across module fixtures; isolate settings."""
    global _session_app
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope,
                      str(tmp_path_factory.mktemp('qt_settings')))
    _session_app = QApplication.instance() or QApplication([])
    app = _session_app
    app.setOrganizationName('SASHoldSpaceQA')
    app.setApplicationName('HoldSpaceTests')
    app.setQuitOnLastWindowClosed(False)
    yield app
    app.closeAllWindows()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()


def wait_until(predicate, timeout=30):
    deadline = time.monotonic() + timeout
    while not predicate():
        if time.monotonic() > deadline:
            pytest.fail('Preview did not become ready within 30 seconds')
        QTest.qWait(20)


def wait_for_preview_workers(timeout=30):
    from setiastro.saspro.thread_keeper import LIVE_THREADS, thread_running
    deadline = time.monotonic() + timeout
    while any(thread_running(thread) for thread in list(LIVE_THREADS)):
        if time.monotonic() > deadline:
            pytest.fail('Preview workers did not finish within 30 seconds')
        QTest.qWait(20)
    QTest.qWait(20)  # Deliver queued result/finished signals.


@pytest.fixture(autouse=True)
def finish_preview_workers(request):
    if request.node.path.name.startswith('test_hold_space'):
        yield
        wait_for_preview_workers()
    else:
        yield
