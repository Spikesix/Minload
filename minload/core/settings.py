from pathlib import Path
from PySide6.QtCore import QSettings, QStandardPaths
from .paths import project_root, stored_path, resolve_path

class Settings:
    def __init__(self):
        self.root = project_root()
        (self.root / 'data').mkdir(parents=True, exist_ok=True)
        self.store = QSettings(str(self.root / 'data' / 'settings.ini'), QSettings.Format.IniFormat)
    def get(self, name, default=''):
        return self.store.value(name, default, type=str)
    def set(self, name, value):
        self.store.setValue(name, value); self.store.sync()
        if self.store.status() != QSettings.Status.NoError:
            raise OSError('Cannot save settings in the application folder.')
    @property
    def folder(self):
        default = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation) or str(Path.home()))
        value = resolve_path(self.get('folder', str(default)), self.root)
        return str(value if value.is_dir() else default if default.is_dir() else Path.home())
    def set_folder(self, value): self.set('folder', stored_path(value, self.root))
    @property
    def tool_folder(self): return resolve_path(self.get('toolFolder','data/tools'),self.root)
    def set_tool_folder(self, value): self.set('toolFolder',stored_path(value,self.root))
    @property
    def system_tools(self): return self.get('systemTools','false').lower() == 'true'
