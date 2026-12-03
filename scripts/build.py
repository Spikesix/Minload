"""Build the Windows portable release on the target OS. Media engines are never bundled.

Output:
  dist/Minload Studio/                     the app folder (Minload Studio.exe + _internal)
  Minload-Studio-<version>-win64-portable.zip   at the project root, ready to hand out
  Minload-Studio-<version>-win64-Setup.exe      at the project root, when Inno Setup 6 is installed
Run:  python -m pip install ".[build]"   then   python scripts/build.py   [--no-zip] [--no-installer]
The build stops before anything is packaged if a regression test, the UI smoke test,
or the smoke test of the built program fails.
"""
from pathlib import Path
import os, platform, shutil, subprocess, sys, zipfile

root = Path(__file__).resolve().parents[1]
os.chdir(root)
sys.path.insert(0, str(root))
from minload import __version__  # noqa: E402

VERSION = __version__.partition('b')[0]
NAME = 'Minload Studio'
work = root / 'build'
dist = root / 'dist'
app_dir = dist / NAME
arch = {'amd64': 'win64', 'x86_64': 'win64', 'arm64': 'arm64'}.get(platform.machine().lower(), platform.machine().lower())
zip_path = root / f'Minload-Studio-{VERSION}-{arch}-portable.zip'


def checked(args, what, **kw):
    print(f'Checking: {what}', flush=True)
    env = dict(os.environ, QT_QPA_PLATFORM='offscreen')
    try: code = subprocess.run(args, env=env, **kw).returncode
    except (OSError, subprocess.TimeoutExpired) as e: code = str(e)
    if code: raise SystemExit(f'Build stopped: {what} failed ({code}). Nothing was packaged.')


def run_tests():
    """Every regression test and the UI smoke test must pass before anything is built."""
    checked([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests'], 'the regression tests', cwd=root, timeout=1800)
    checked([sys.executable, '-m', 'minload', '--smoke-test'], 'the UI smoke test', cwd=root, timeout=300)


def smoke_built():
    """The built program must start and pass the same smoke test, with its own bundled Python."""
    exe = app_dir / (NAME + ('.exe' if sys.platform == 'win32' else ''))
    try: checked([str(exe), '--smoke-test'], 'the smoke test of the built program', cwd=app_dir, timeout=300)
    finally: shutil.rmtree(app_dir / 'data', ignore_errors=True)   # created by that run; a release never ships one


def version_file():
    nums = tuple(int(x) for x in (VERSION + '.0.0').split('.')[:4])
    text = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={nums}, prodvers={nums}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('040904B0', [
    StringStruct('CompanyName', 'Minload Studio'),
    StringStruct('FileDescription', 'Minload Studio: local media downloader and converter'),
    StringStruct('FileVersion', '{VERSION}'),
    StringStruct('InternalName', 'Minload Studio'),
    StringStruct('LegalCopyright', 'MIT License'),
    StringStruct('OriginalFilename', 'Minload Studio.exe'),
    StringStruct('ProductName', 'Minload Studio'),
    StringStruct('ProductVersion', '{VERSION}')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])])
"""
    work.mkdir(exist_ok=True)
    path = work / 'version_info.txt'; path.write_text(text, encoding='utf-8')
    return path


def build():
    shutil.rmtree(app_dir, ignore_errors=True)
    sep = os.pathsep
    args = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--windowed', '--onedir', '--name', NAME,
            '--distpath', str(dist), '--workpath', str(work), '--specpath', str(work),
            '--add-data', f'{root / "minload" / "ui"}{sep}minload/ui',
            '--add-data', f'{root / "minload" / "assets"}{sep}minload/assets',
            '--hidden-import', 'PySide6.QtQuick', '--hidden-import', 'PySide6.QtQuickControls2',
            '--hidden-import', 'PySide6.QtNetwork', '--hidden-import', 'PySide6.QtSvg',
            '--exclude-module', 'tkinter', '--exclude-module', 'unittest', '--exclude-module', 'pydoc',
            str(root / 'main.py')]
    if sys.platform == 'win32':
        args += ['--icon', str(root / 'minload' / 'assets' / 'icon.ico'), '--version-file', str(version_file())]
    subprocess.run(args, check=True)


def notices():
    shutil.copy2(root / 'LICENSE', app_dir / 'LICENSE.txt')
    (app_dir / 'THIRD-PARTY-NOTICES.txt').write_text(
        'Minload Studio is MIT licensed (LICENSE.txt). It includes:\n\n'
        '- Qt 6 and Qt for Python (PySide6), LGPL-3.0. The Qt libraries ship as separate files in _internal\\ and can be replaced.\n'
        '  Source: https://code.qt.io  License: https://www.gnu.org/licenses/lgpl-3.0.html\n'
        '- Python runtime, PSF License 2.0. https://docs.python.org/3/license.html\n'
        '- Overpass and Overpass Mono typefaces, SIL Open Font License 1.1 (_internal\\minload\\assets\\fonts\\OFL.txt).\n\n'
        'Media engines are NOT included. On request, Minload downloads them from their official GitHub releases:\n'
        '- yt-dlp (Unlicense), https://github.com/yt-dlp/yt-dlp\n'
        '- FFmpeg/FFprobe GPL builds from BtbN/FFmpeg-Builds (GPL-3.0), https://github.com/BtbN/FFmpeg-Builds\n'
        '- Deno (MIT), https://github.com/denoland/deno\n', encoding='utf-8')
    (app_dir / 'README.txt').write_text(
        f'Minload Studio {VERSION}\n'
        '=====================\n\n'
        'Installed with Setup: start Minload from the Start menu. Remove it from Settings > Apps.\n'
        'Portable zip: extract the folder anywhere you can write to (Desktop, Documents, a USB stick) and run "Minload Studio.exe".\n'
        'Neither needs admin rights.\n\n'
        'On first launch, a short guide asks where each engine (yt-dlp, FFmpeg, Deno) should come from:\n'
        "a copy already on this computer, a download into Minload's folder, or not now. Nothing is downloaded until you confirm.\n\n"
        'Everything Minload stores (settings, history, caches, engines) lives in the "data" folder created beside the program.\n'
        'Portable: to move Minload, move the whole folder; to remove it, delete the folder.\n'
        'Installed: uninstalling asks whether to keep this data. Your downloaded media is never touched.\n\n'
        'Windows may show "Windows protected your PC" for a new, unsigned program: choose More info > Run anyway.\n', encoding='utf-8')


def package():
    if (app_dir / 'data').exists():
        raise SystemExit('Refusing to package: a data folder exists inside the build output.')
    zip_path.unlink(missing_ok=True)
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path in sorted(app_dir.rglob('*')):
            if path.is_file(): z.write(path, Path(NAME) / path.relative_to(app_dir))
    print(f'Portable zip: {zip_path} ({zip_path.stat().st_size / 1048576:.1f} MB)')


def find_iscc():
    candidates = [os.environ.get('ISCC', ''),
                  os.path.join(os.environ.get('ProgramFiles(x86)', ''), 'Inno Setup 6', 'ISCC.exe'),
                  os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Programs', 'Inno Setup 6', 'ISCC.exe')]
    return next((c for c in candidates if c and Path(c).is_file()), shutil.which('iscc') or '')


def installer():
    iscc = find_iscc()
    if not iscc: print('Inno Setup 6 not found: skipped the installer (portable zip only).'); return
    if (app_dir / 'data').exists(): raise SystemExit('Refusing to build the installer: a data folder exists inside the build output.')
    if VERSION in {'26.3.1', '26.4.0'}:
        check_legacy_manifest()
    subprocess.run([iscc, '/Q', f'/DAppVersion={VERSION}', str(root / 'scripts' / 'Minload.iss')], check=True)
    out = root / f'Minload-Studio-{VERSION}-{arch}-Setup.exe'
    print(f'Installer: {out} ({out.stat().st_size / 1048576:.1f} MB)')


def check_legacy_manifest():
    manifest = root / 'scripts' / 'Legacy-26.3.0-DLLs.iss'
    for line in manifest.read_text(encoding='ascii').splitlines():
        if '|' in line:
            relative = line.strip().split('|', 1)[0].removeprefix("'")
            if (app_dir / relative).exists():
                raise SystemExit(f'Legacy cleanup would remove a file in the new payload: {relative}')


if __name__ == '__main__':
    run_tests(); build(); notices(); smoke_built()
    if '--no-zip' not in sys.argv: package()
    if sys.platform == 'win32' and '--no-installer' not in sys.argv: installer()
