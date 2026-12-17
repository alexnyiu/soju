"""Opt-in pointer support for x64 Unity 6 players in the standard Steam bottle."""
import fcntl
import hashlib
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SHIM = ROOT / "third_party/unity6-pointer/version.dll"
# Accept the earlier source build when removing a previously installed copy.
KNOWN = {
    "0f44d1c9a9dba9c0a838b42f5a9c0d0875a415a380dcbb6c7c1672e273ace4b7",
    "9f058bc44344f96d6fac6a20ad619353049e042ee2133d3f990e33371146abb5",
}


def eligible(prefix, exe):
    library = prefix / "drive_c/Program Files (x86)/Steam/steamapps/common"
    if not exe or "\\" in exe.name or not (exe.parent / "UnityPlayer.dll").is_file():
        return False
    try:
        exe.resolve().relative_to(library.resolve())
        with (exe.parent / (exe.stem + "_Data") / "globalgamemanagers").open("rb") as f:
            # Version 22 serialized files have a 48-byte header.
            f.seek(48)
            return f.read(5) == b"6000."
    except (ValueError, OSError):
        return False


def installed(exe):
    stamp = exe.parent / ".soju-unity6.sha256"
    dll = exe.parent / "version.dll"
    if stamp.is_symlink() or dll.is_symlink():
        raise ValueError("A linked mouse fix file already exists.")
    if not stamp.exists():
        if any(p.name.lower() == "version.dll" for p in exe.parent.iterdir()):
            raise ValueError("This game already has a version.dll. Soju left it in place.")
        return False
    digest = stamp.read_text().strip().split(" ")[0]
    if digest not in KNOWN or not dll.is_file() or hashlib.sha256(dll.read_bytes()).hexdigest() != digest:
        raise ValueError("The mouse fix files have changed. Check the game folder.")
    return True


def registry(prefix, exe, action, *args):
    key = rf"HKCU\Software\Wine\AppDefaults\{exe.name}\DllOverrides"
    cmd = ['bash', '-c', 'source "$1"; shift; exec "$STEAM_WINE_ROOT/bin/wine" reg "$@"',
           'soju', str(ROOT / 'scripts/steam-runtime.sh'), action, key, '/v', 'version', *args]
    result = subprocess.run(cmd, env=dict(os.environ, WINEPREFIX=str(prefix), WINEDEBUG="-all"),
                            capture_output=True, text=True, errors="replace")
    if result.returncode:
        if action == "query" and result.returncode == 1 and "unable to find" in (
                result.stdout + result.stderr).lower():
            return None
        raise ValueError("Could not access the game's Wine settings. Close the game and try again.")
    if action == "query":
        return bool(re.search(r"REG_SZ\s+native,builtin\s*$", result.stdout))


def set_enabled(prefix, exe, enable):
    dll = exe.parent / "version.dll"
    stamp = exe.parent / ".soju-unity6.sha256"
    with (prefix / ".soju-unity6.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if installed(exe) == enable:
            return
        override = registry(prefix, exe, "query")
        if enable:
            if override is not None:
                raise ValueError("This program already has a Wine version override.")
            data = SHIM.read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            if digest not in KNOWN:
                raise ValueError("The bundled mouse fix is damaged. Reinstall Soju.")
            created = []
            try:
                for path, content in ((dll, data), (stamp, (digest + "\n").encode())):
                    with path.open("xb") as f:
                        created.append(path)
                        f.write(content)
                registry(prefix, exe, "add", "/d", "native,builtin", "/f")
            except Exception:
                for path in reversed(created):
                    path.unlink(missing_ok=True)
                raise
        else:
            if override is False:
                raise ValueError("The Wine override changed. Soju left it in place.")
            if override:
                registry(prefix, exe, "delete", "/f")
            dll.unlink()
            stamp.unlink()
