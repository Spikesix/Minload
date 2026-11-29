import sys, os
from pathlib import Path
from PySide6.QtGui import QGuiApplication, QIcon, QFontDatabase
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtCore import QTimer
from .controller import Controller
from .core.paths import data_root

PAGES = 5


def load_fonts(base):
    families = set()
    for font in sorted((base / 'assets' / 'fonts').glob('*.ttf')):
        ident = QFontDatabase.addApplicationFont(str(font))
        if ident >= 0: families.update(QFontDatabase.applicationFontFamilies(ident))
    return families


def main():
    os.environ["DENO_DIR"] = str(data_root() / "cache" / "deno")
    app=QGuiApplication(sys.argv); app.setOrganizationName('Minload Studio'); app.setApplicationName('Minload Studio')
    # Every control is drawn by Minload's own components, so the unstyled Basic style is the right base.
    QQuickStyle.setStyle('Basic')
    base=Path(__file__).resolve().parent
    app.setWindowIcon(QIcon(str(base/'assets'/'icon.ico')))
    load_fonts(base)
    controller=Controller(); engine=QQmlApplicationEngine(); engine.rootContext().setContextProperty('backend',controller)
    warnings=[]
    def capture(errors):
        warnings.extend(e.toString() for e in errors)
    engine.warnings.connect(capture)
    engine.load(str(base/'ui'/'Main.qml'))
    if not engine.rootObjects():
        for warning in warnings: print(warning,file=sys.stderr)
        controller.history.close(); return 1
    smoke='--smoke-test' in sys.argv
    if smoke:
        win=engine.rootObjects()[0]
        from PySide6.QtCore import QMetaObject, Q_ARG
        broken=[]
        def visit(i):
            # go through the same function the sidebar uses, so a broken navigation fails the test
            QMetaObject.invokeMethod(win,'goTo',Q_ARG('QVariant',i))
            if win.property('page')!=i: broken.append(i)
        for i in range(PAGES*2): QTimer.singleShot(150+i*160,lambda i=i:visit(i%PAGES))
        def finish():
            if broken: warnings.append(f'Navigation did not reach pages {sorted(set(broken))}')
            if warnings:
                for warning in warnings: print(warning,file=sys.stderr)
                app.exit(1)
            else: print('UI smoke test passed'); app.quit()
        QTimer.singleShot(150+PAGES*2*160+400,finish)
    result=app.exec(); controller.timer.stop(); controller.history.close(); return result

if __name__=='__main__': sys.exit(main())
