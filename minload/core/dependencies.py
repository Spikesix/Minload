"""User-local tools; install only explicit, digest-verified upstream release assets."""
import hashlib, json, os, platform, shutil, tempfile, urllib.request, zipfile, tarfile, re, subprocess
from pathlib import Path

TOOLS = ('yt-dlp','ffmpeg','ffprobe','deno')
# User-facing groups. FFmpeg and FFprobe always travel together as one upstream bundle.
BUNDLES = {'yt-dlp': ('yt-dlp',), 'ffmpeg': ('ffmpeg','ffprobe'), 'deno': ('deno',)}
REPOS = {'yt-dlp': 'yt-dlp/yt-dlp', 'ffmpeg': 'FFmpeg-Builds/FFmpeg-Builds', 'deno': 'denoland/deno'}
MARKER = '.minload-engines.json'
_last_release = {}

def suffix(): return '.exe' if platform.system() == 'Windows' else ''

# Windows yt-dlp ships as a folder build: it starts in about a second instead of unpacking itself on every run.
ONEDIR = {'yt-dlp_win.zip': 'yt-dlp', 'yt-dlp_win_arm64.zip': 'yt-dlp'}

def _local(root, name):
    for local in (Path(root) / name / (name + suffix()), Path(root) / (name + suffix())):
        if local.is_file() and os.access(local, os.X_OK): return str(local.resolve())
    return ''

def is_legacy_onefile(root, name='yt-dlp'):
    """True when the portable yt-dlp is the slow self-unpacking single file on Windows."""
    return platform.system() == 'Windows' and not (Path(root) / name / (name + suffix())).is_file() and (Path(root) / (name + suffix())).is_file()

def discover(root, allow_system=False):
    result = {}
    for name in TOOLS:
        result[name] = _local(root, name) or (shutil.which(name) or '' if allow_system else '')
    return result

def system_copies(root=None):
    """Copies already installed on this computer (PATH), excluding the portable folder itself."""
    found = {}
    portable = Path(root).resolve() if root else None
    for name in TOOLS:
        path = shutil.which(name) or ''
        if path and portable and Path(path).resolve().parent == portable: path = ''
        found[name] = str(Path(path).resolve()) if path else ''
    return found

def resolve(root, sources, system=None):
    """Pick each bundle's executable from the portable folder or, when the user chose it, the system copy."""
    system = system_copies(root) if system is None else system
    result = {}
    for bundle, names in BUNDLES.items():
        use_system = sources.get(bundle) == 'system' and all(system.get(n) for n in names)
        for n in names: result[n] = system.get(n, '') if use_system else _local(root, n)
    return result

def version(path, name):
    """Short human version string, or '' when the binary cannot report one."""
    if not path: return ''
    flags = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
    option = '-version' if name in ('ffmpeg','ffprobe') else '--version'
    try:
        out = subprocess.run([str(path), option], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=15, **flags).stdout
    except (OSError, subprocess.SubprocessError): return ''
    first = (out.strip().splitlines() or [''])[0].strip()
    if name in ('ffmpeg','ffprobe'):
        m = re.search(r'version\s+(\S+)', first)
        raw = m.group(1) if m else first
        tidy = re.match(r'n?(\d+(?:\.\d+)+)', raw) or re.match(r'(N-\d+)', raw)
        return tidy.group(1) if tidy else raw[:24]
    if name == 'deno':
        m = re.search(r'deno\s+(\S+)', first); return m.group(1) if m else first[:40]
    return first[:40]

def installed_marker(root):
    try: return json.loads((Path(root) / MARKER).read_text(encoding='utf-8'))
    except (OSError, ValueError): return {}

def _write_marker(root, bundle, info):
    data = installed_marker(root); data[bundle] = info
    try: (Path(root) / MARKER).write_text(json.dumps(data, indent=1), encoding='utf-8')
    except OSError: pass

def _normal(v): return (v or '').strip().lstrip('v')

def check_updates(root, current):
    """Compare installed engines with upstream. current maps bundle -> {'version','portable'}."""
    result = {}; marker = installed_marker(root)
    for bundle, repo in REPOS.items():
        info = current.get(bundle) or {}
        if not info.get('version'): result[bundle] = {'state': 'missing', 'latest': ''}; continue
        try:
            endpoint = 'releases/tags/latest' if bundle == 'ffmpeg' else 'releases/latest'
            with fetch(f'https://api.github.com/repos/{repo}/{endpoint}') as response: data = json.load(response)
        except Exception as e:
            result[bundle] = {'state': 'unknown', 'latest': '', 'error': str(e)[:160]}; continue
        if bundle == 'ffmpeg':
            stamp = (data.get('published_at') or data.get('created_at') or '')[:10]
            latest = 'build ' + stamp if stamp else 'rolling build'
            mine = (marker.get('ffmpeg') or {}).get('published', '')[:10]
            state = 'unknown' if not info.get('portable') or not mine else ('current' if mine >= stamp else 'available')
        else:
            latest = _normal(data.get('tag_name'))
            state = 'current' if _normal(info['version']) == latest else 'available'
            if bundle == 'yt-dlp' and info.get('portable') and is_legacy_onefile(root):
                state = 'available'; latest = latest + ' (fast-start build)'
        result[bundle] = {'state': state, 'latest': latest}
    return result

def assets_for(system, machine):
    arch = {'amd64':'x64','x86_64':'x64','arm64':'arm64','aarch64':'arm64'}.get(machine.lower())
    if not arch: raise RuntimeError('Automatic installation is not supported on this architecture.')
    if system == 'Windows':
        return [('yt-dlp/yt-dlp','yt-dlp_win.zip' if arch=='x64' else 'yt-dlp_win_arm64.zip',('yt-dlp',)), ('denoland/deno',f'deno-{"x86_64" if arch=="x64" else "aarch64"}-pc-windows-msvc.zip',('deno',)), ('FFmpeg-Builds/FFmpeg-Builds',f'ffmpeg-master-latest-win{"64" if arch=="x64" else "arm64"}-gpl.zip',('ffmpeg','ffprobe'))]
    if system == 'Linux':
        return [('yt-dlp/yt-dlp','yt-dlp_linux' if arch=='x64' else 'yt-dlp_linux_aarch64',('yt-dlp',)), ('denoland/deno',f'deno-{"x86_64" if arch=="x64" else "aarch64"}-unknown-linux-gnu.zip',('deno',)), ('FFmpeg-Builds/FFmpeg-Builds',f'ffmpeg-master-latest-linux{"64" if arch=="x64" else "arm64"}-gpl.tar.xz',('ffmpeg','ffprobe'))]
    if system == 'Darwin':
        return [('yt-dlp/yt-dlp','yt-dlp_macos',('yt-dlp',)), ('denoland/deno',f'deno-{"x86_64" if arch=="x64" else "aarch64"}-apple-darwin.zip',('deno',))]
    raise RuntimeError('Unsupported operating system.')

def fetch(url):
    return urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Minload-Studio','Accept':'application/vnd.github+json'}),timeout=45)

def release_asset(repo, name):
    endpoint = 'releases/tags/latest' if repo == 'FFmpeg-Builds/FFmpeg-Builds' else 'releases/latest'
    with fetch(f'https://api.github.com/repos/{repo}/{endpoint}') as response:
        data = json.load(response)
    _last_release[repo] = {'tag': _normal(data.get('tag_name')), 'published': data.get('published_at') or data.get('created_at') or ''}
    for asset in data['assets']:
        if asset['name'] == name:
            digest = asset.get('digest') or ''
            if not re.fullmatch(r'sha256:[a-fA-F0-9]{64}', digest): raise RuntimeError(f'No published SHA-256 for {name}; use a trusted manual installation.')
            url = asset['browser_download_url']
            if not url.startswith('https://github.com/'): raise RuntimeError('Unexpected asset URL')
            return url,digest[7:].lower()
    raise RuntimeError(f'Upstream release does not contain {name}.')

def download(url, expected, target, notify=lambda x:None, progress=lambda done,total:None):
    h = hashlib.sha256(); size = 0
    with fetch(url) as r, open(target,'wb') as f:
        total = r.headers.get('Content-Length')
        total = int(total) if total and str(total).isdigit() else 0
        while chunk := r.read(1024*1024):
            size += len(chunk); progress(size, total)
            if size // (5*1024*1024) != (size-len(chunk)) // (5*1024*1024):
                notify(f'Downloading {target.parent.name}: {size/1048576:.0f} MB' + (f' / {total/1048576:.0f} MB' if total else ''))
            if size > 600*1024*1024: raise RuntimeError('Release exceeds size limit.')
            h.update(chunk); f.write(chunk)
    if h.hexdigest() != expected: raise RuntimeError('SHA-256 mismatch; asset rejected.')

def extract(asset, name, outputs, stage):
    for output in outputs:
        basename = output + suffix(); dest = stage / basename
        if name.endswith('.zip'):
            with zipfile.ZipFile(asset) as z:
                entries = [x for x in z.infolist() if not x.is_dir() and Path(x.filename).name == basename and x.file_size < 350*1024*1024]
                if len(entries)!=1: raise RuntimeError(f'Missing or ambiguous {basename}')
                with z.open(entries[0]) as src, dest.open('wb') as dst: shutil.copyfileobj(src,dst)
        elif name.endswith('.tar.xz'):
            with tarfile.open(asset,'r:xz') as t:
                entries = [x for x in t if x.isfile() and Path(x.name).name == basename and x.size < 350*1024*1024]
                if len(entries)!=1: raise RuntimeError(f'Missing or ambiguous {basename}')
                with t.extractfile(entries[0]) as src, dest.open('wb') as dst: shutil.copyfileobj(src,dst)
        else: shutil.copyfile(asset,dest)
        dest.chmod(0o755)

def extract_tree(asset, folder):
    """Unpack a whole release folder, refusing absolute paths, parent references and oversized archives."""
    folder.mkdir(parents=True, exist_ok=True)
    root = folder.resolve(); total = 0
    with zipfile.ZipFile(asset) as z:
        for info in z.infolist():
            name = info.filename.replace('\\', '/')
            if not name or name.startswith('/') or ':' in name.split('/')[0] or any(part == '..' for part in name.split('/')):
                raise RuntimeError('Unsafe path in release archive; asset rejected.')
            total += info.file_size
            if total > 500 * 1024 * 1024: raise RuntimeError('Release exceeds size limit.')
            target = (folder / name).resolve()
            if root not in target.parents and target != root: raise RuntimeError('Unsafe path in release archive; asset rejected.')
            if info.is_dir(): target.mkdir(parents=True, exist_ok=True); continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, target.open('wb') as dst: shutil.copyfileobj(src, dst)
    # Some archives wrap everything in one top-level folder; lift it so the executable sits at the top.
    entries = list(folder.iterdir())
    if len(entries) == 1 and entries[0].is_dir():
        inner = entries[0]
        for child in list(inner.iterdir()): os.replace(child, folder / child.name)
        inner.rmdir()

def publish_dir(stage_dir, root, name):
    """Replace root/name with a verified folder build; restore the previous folder if anything fails."""
    validate_binary(stage_dir / (name + suffix()), name)
    dest = Path(root) / name; backup = stage_dir.parent / (name + '.previous')
    moved = False
    try:
        if dest.exists(): os.replace(dest, backup); moved = True
        os.replace(stage_dir, dest)
    except Exception:
        if moved and not dest.exists(): os.replace(backup, dest)
        raise
    legacy = Path(root) / (name + suffix())
    try: legacy.unlink(missing_ok=True)   # the old single-file build in Minload's own folder
    except OSError: pass

def validate_binary(path, name):
    flags = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
    option = '-version' if name in ('ffmpeg','ffprobe') else '--version'
    result = subprocess.run([str(path),option], stdin=subprocess.DEVNULL, capture_output=True, timeout=20, **flags)
    if result.returncode: raise RuntimeError(f'{name} failed its version check (exit {result.returncode}).')

def publish(stage, root, outputs):
    # Validate the entire group before replacing any installed file. Roll back on failure.
    for name in outputs: validate_binary(stage/(name+suffix()),name)
    backups = {}; written = []
    try:
        for name in outputs:
            file=name+suffix(); dest=root/file
            if dest.exists():
                backup=stage/(file+'.previous'); shutil.copy2(dest,backup); backups[file]=backup
            os.replace(stage/file,dest); written.append(file)
    except Exception:
        for file in reversed(written):
            if file in backups: os.replace(backups[file],root/file)
            else: (root/file).unlink(missing_ok=True)
        raise

def friendly_error(e):
    """Name the problem and the way out, instead of a raw exception."""
    import socket, urllib.error
    if isinstance(e, urllib.error.HTTPError):
        if e.code in (403, 429): return 'GitHub is limiting requests from this network right now. Wait a few minutes and try again.'
        if e.code == 404: return 'The official release could not be found on GitHub. Try again later.'
        return f'GitHub answered with an error ({e.code}). Try again in a moment.'
    if isinstance(e, (socket.timeout, TimeoutError)): return 'The connection to GitHub timed out. Check the internet connection and try again.'
    if isinstance(e, urllib.error.URLError): return 'Could not reach GitHub. Check the internet connection (or a firewall) and try again.'
    if isinstance(e, PermissionError): return 'Windows refused to write to the engine folder. Choose a folder you can write to, or close programs using these files.'
    if isinstance(e, OSError) and getattr(e, 'errno', None) == 28: return 'The disk is full. Free some space and try again.'
    return str(e)

def bundle_of(outputs): return 'ffmpeg' if 'ffmpeg' in outputs else outputs[0]

def install(root, update=False, notify=lambda x:None, selected=None, progress=lambda bundle,done,total:None, step=lambda bundle,state,detail='':None):
    """step(bundle, state, detail) reports: queued, checking, downloading, unpacking, verifying, done, failed."""
    selected = set(TOOLS if selected is None else selected)
    if not selected or not selected.issubset(TOOLS): raise ValueError('Select valid media engines.')
    # FFmpeg and FFprobe are supplied and updated as a single upstream bundle.
    if selected & {'ffmpeg','ffprobe'}: selected.update(('ffmpeg','ffprobe'))
    root = Path(root); root.mkdir(parents=True,exist_ok=True)
    errors=[]
    plan=[a for a in assets_for(platform.system(),platform.machine()) if selected.intersection(a[2])]
    for _repo,_name,outputs in plan: step(bundle_of(outputs),'queued')
    for repo,name,outputs in plan:
        bundle = bundle_of(outputs)
        current = discover(root)
        if not update and all(current[x] for x in outputs) and not (name in ONEDIR and is_legacy_onefile(root)):
            step(bundle,'done',current[outputs[0]]); continue
        try:
            step(bundle,'checking'); notify('Checking '+name)
            url,digest = release_asset(repo,name)
            with tempfile.TemporaryDirectory(dir=root) as tmp:
                stage = Path(tmp); asset=stage/'asset'
                step(bundle,'downloading'); notify('Downloading '+name)
                download(url,digest,asset,lambda text:notify(text.replace(stage.name,name)),lambda done,total:progress(bundle,done,total))
                if name in ONEDIR:
                    step(bundle,'unpacking'); notify('Unpacking '+name); extract_tree(asset, stage/'tree')
                    step(bundle,'verifying'); notify('Verifying '+', '.join(outputs)); publish_dir(stage/'tree', root, ONEDIR[name])
                else:
                    step(bundle,'unpacking'); extract(asset,name,outputs,stage)
                    step(bundle,'verifying'); notify('Verifying '+', '.join(outputs)); publish(stage,root,outputs)
            if repo in _last_release: _write_marker(root, bundle, _last_release[repo])
            where = _local(root, outputs[0])
            notify('Installed '+', '.join(outputs)+' in '+where); step(bundle,'done',where)
        except Exception as e:
            text = friendly_error(e); errors.append(text); notify(text); step(bundle,'failed',text)
    if platform.system()=='Darwin' and selected.intersection(('ffmpeg','ffprobe')) and not all(discover(root)[x] for x in ('ffmpeg','ffprobe')): errors.append('On macOS install FFmpeg with Homebrew: brew install ffmpeg')
    return errors
