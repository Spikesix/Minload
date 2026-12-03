"""Verify the Qt controller and QML playlist queue together without network access."""
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import PropertyMock, patch

try:
    from PySide6.QtCore import Q_ARG, QMetaObject, QObject, Qt
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtQuickControls2 import QQuickStyle
    from minload.controller import Controller
    from minload.core.settings import Settings
except ImportError:
    QGuiApplication = None

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipIf(QGuiApplication is None, 'PySide6 required')
class PlaylistUI(unittest.TestCase):
    def wait(self, check):
        deadline = time.monotonic() + 10
        while not check():
            self.assertLess(time.monotonic(), deadline, 'QML did not reach the expected state.')
            self.app.processEvents()
            time.sleep(.025)

    def invoke(self, object_, name, *args):
        self.assertTrue(QMetaObject.invokeMethod(object_, name, Qt.ConnectionType.DirectConnection,
                                               *(Q_ARG('QVariant', arg) for arg in args)))

    def test_queue_second_source_and_retain_row_edits(self):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        self.app = QGuiApplication.instance() or QGuiApplication([])
        QQuickStyle.setStyle('Basic')
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Path(temporary)
            with patch('minload.controller.data_root', return_value=fixture / 'data'), \
                 patch('minload.core.settings.project_root', return_value=fixture), \
                 patch.object(Settings, 'folder', new_callable=PropertyMock, return_value=str(fixture)), \
                 patch.object(Controller, '_resolve'):
                backend = Controller()
                backend.tools = dict.fromkeys(('yt-dlp', 'ffmpeg', 'ffprobe'), 'fixture')
                tick = backend.manager.tick
                try:
                    with patch.object(backend.manager, 'tick', side_effect=lambda tools, blocked: tick(tools, True)):
                        engine = QQmlApplicationEngine()
                        warnings = []
                        engine.warnings.connect(lambda entries: warnings.extend(e.toString() for e in entries))
                        engine.rootContext().setContextProperty('backend', backend)
                        engine.load(str(ROOT / 'minload/ui/Main.qml'))
                        self.assertTrue(engine.rootObjects(), warnings)
                        win = engine.rootObjects()[0]
                        self.invoke(win, 'goTo', 0)
                        self.wait(lambda: win.findChild(QObject, 'downloadPage') is not None)
                        page = win.findChild(QObject, 'downloadPage')
                        self.scenario(fixture, backend, page)
                        self.assertFalse(warnings)
                        del page, win, engine
                finally:
                    backend.timer.stop()
                    backend.history.close()

    def scenario(self, fixture, backend, page):
        first, second = fixture / 'First.m3u', fixture / 'Second.m3u'
        first.write_text('https://www.youtube.com/watch?v=aaaaaaaaaaa\n', encoding='utf-8')
        second.write_text('https://www.youtube.com/watch?v=bbbbbbbbbbb\n', encoding='utf-8')
        for count, source in enumerate((first, second), 1):
            self.invoke(page, 'loadLists', [source.as_uri()])
            self.wait(lambda: bool(page.property('fromFile')))
            self.assertTrue(page.property('ready'))
            self.invoke(page, 'start')
            self.wait(lambda: len(backend.jobs) == count and not page.property('fromFile'))
            self.assertTrue(page.property('batchActive'))
        self.assertEqual(backend.batches['Download'], [job['id'] for job in backend.jobs])

        self.invoke(page, 'loadLists', [first.as_uri()])
        self.wait(lambda: bool(page.property('fromFile')))
        original_id = backend.playlists[0]['key']
        self.invoke(page, 'setList', 0, 'name', 'Renamed')
        self.invoke(page, 'loadLists', [second.as_uri()])
        self.wait(lambda: len(backend.playlists) == 2)
        result = page.property('lists').toVariant()
        self.assertEqual((result[0]['key'], result[0]['name'], result[0]['picked']), (original_id, 'Renamed', True))
        self.assertEqual((result[1]['name'], result[1]['picked']), ('Second', False))
