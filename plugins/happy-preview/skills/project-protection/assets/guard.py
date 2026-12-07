"""Local accident prevention. Requires Python 3 and Gitleaks 8.24+."""
import hashlib
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
from pathlib import Path


GITLEAKS_VERSION = '8.30.1'
MINIMUM_GITLEAKS = (8, 24, 0)
# Official release archive SHA-256 followed by the SHA-256 of its executable.
RELEASE_HASHES = {
    'windows_x64.zip': (
        'd29144deff3a68aa93ced33dddf84b7fdc26070add4aa0f4513094c8332afc4e',
        '17157e2ee8b76fc8b1d8bee607a250e34b8a8023c8bc81822d4b5ee4d78fcb7c',
    ),
    'windows_arm64.zip': (
        'b95f5e4f5c425cedca7ee203d9afd29597e692c4924a12ed42f970537c72cc0f',
        '200df852fdecbedb19a33960657333cba5e231740bc8968972b507b50f93b194',
    ),
    'linux_x64.tar.gz': (
        '551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb',
        '88f91962aa2f93ac6ab281d553b9e125f5197bbbce38f9f2437f7299c32e5509',
    ),
    'linux_arm64.tar.gz': (
        'e4a487ee7ccd7d3a7f7ec08657610aa3606637dab924210b3aee62570fb4b080',
        '00e91bbe655bd7c47753e8cfe61cb76ea1a5d7e7702fe161ee40102b46b3823b',
    ),
    'darwin_x64.tar.gz': (
        'dfe101a4db2255fc85120ac7f3d25e4342c3c20cf749f2c20a18081af1952709',
        'cee01fea7173f1b779dff188e1c26ecbcb4027d394acc573b23aaf0be260e291',
    ),
    'darwin_arm64.tar.gz': (
        'b40ab0ae55c505963e365f271a8d3846efbc170aa17f2607f13df610a9aeb6a5',
        'ba52fb1bfabbcde42f032afad3d6e0b19dff8ed105229a16e7caa338bbc0e84f',
    ),
}


def gitleaks_release():
    system = 'windows' if sys.platform == 'win32' else sys.platform
    machine = platform.machine().lower()
    architecture = {'amd64': 'x64', 'x86_64': 'x64', 'arm64': 'arm64', 'aarch64': 'arm64'}.get(machine)
    extension = 'zip' if system == 'windows' else 'tar.gz'
    asset = f'{system}_{architecture}.{extension}'
    hashes = RELEASE_HASHES.get(asset)
    if hashes is None:
        return None
    filename = f'gitleaks_{GITLEAKS_VERSION}_{asset}'
    return {
        'version': GITLEAKS_VERSION,
        'url': f'https://github.com/gitleaks/gitleaks/releases/download/v{GITLEAKS_VERSION}/{filename}',
        'archive_sha256': hashes[0],
        'executable_sha256': hashes[1],
        'name': 'gitleaks.exe' if system == 'windows' else 'gitleaks',
    }


def trusted_path(root=None):
    """Never search a relative PATH entry or the checkout for executable tools."""
    checkout = Path.cwd().resolve() if root is None else Path(root).resolve()
    return os.pathsep.join(
        entry for entry in os.get_exec_path()
        if os.path.isabs(entry) and not Path(entry).resolve().is_relative_to(checkout)
    )


def trusted_executable(name, root=None):
    checkout = Path.cwd().resolve() if root is None else Path(root).resolve()
    suffixes = ('.exe', '.com') if sys.platform == 'win32' else ('',)
    for directory in trusted_path(root).split(os.pathsep):
        if not directory:
            continue
        for suffix in suffixes:
            candidate = shutil.which(os.path.join(directory, name + suffix))
            if candidate and not Path(candidate).resolve().is_relative_to(checkout):
                if sys.platform != 'win32' or os.path.splitext(candidate)[1].lower() in ('.exe', '.com'):
                    return candidate
    return None


def scanner_executable(root=None, tool_directory=None):
    directory = Path(__file__).resolve().parent / 'tools' if tool_directory is None else Path(tool_directory)
    marker = directory.parent / 'managed-gitleaks'
    if not os.path.lexists(directory) and not os.path.lexists(marker):
        return trusted_executable('gitleaks') if root is None else trusted_executable('gitleaks', root)
    release = gitleaks_release()
    if release is None:
        raise RuntimeError('Managed Gitleaks is unsupported on this platform')
    binary = directory / release['name']
    notice = directory / 'LICENSE'
    for path in (marker, notice, binary, *binary.parents):
        if path.is_symlink() or (hasattr(path, 'is_junction') and path.is_junction()):
            raise RuntimeError('Managed Gitleaks uses a symlink/junction; reconcile manually')
    if not marker.is_file() or not notice.is_file():
        raise RuntimeError('Managed Gitleaks metadata is missing; reconcile manually')
    if not binary.is_file() or not os.access(binary, os.X_OK):
        raise RuntimeError('Managed Gitleaks is missing or not executable; reconcile manually')
    with binary.open('rb') as stream:
        digest = sha256_stream(stream)
    if digest != release['executable_sha256']:
        raise RuntimeError('Managed Gitleaks checksum mismatch; reconcile manually')
    return str(binary)


def sha256_stream(stream):
    digest = hashlib.sha256()
    for chunk in iter(lambda: stream.read(65536), b''):
        digest.update(chunk)
    return digest.hexdigest()


def scanner_environment(root=None):
    return dict(os.environ, PATH=trusted_path(root), NoDefaultCurrentDirectoryInExePath='1')


def scanner_version(executable, root):
    try:
        result = subprocess.run(
            [executable, 'version'], cwd=root, env=scanner_environment(root),
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding='utf-8', errors='replace', timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise RuntimeError('Gitleaks could not start or timed out; check executable permissions') from error
    version = re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)', result.stdout.strip())
    if result.returncode or not version:
        raise RuntimeError('Gitleaks did not report a valid version')
    return tuple(int(part) for part in version.groups())


def git(*args):
    executable = trusted_executable('git')
    if not executable:
        raise RuntimeError('Git unavailable on trusted PATH')
    return subprocess.check_output([executable, *args], text=True).strip()


def scan_timeout():
    raw = os.environ.get('PROJECT_PROTECTION_SCAN_TIMEOUT', '60')
    try:
        seconds = int(raw)
    except ValueError:
        raise RuntimeError('PROJECT_PROTECTION_SCAN_TIMEOUT must be an integer from 1 to 600 seconds') from None
    if not 1 <= seconds <= 600:
        raise RuntimeError('PROJECT_PROTECTION_SCAN_TIMEOUT must be an integer from 1 to 600 seconds')
    return seconds


def stop_scanner(process):
    if sys.platform == 'win32':
        # taskkill handles the scanner's ordinary child processes on Windows.
        try:
            taskkill = trusted_executable('taskkill')
            if not taskkill:
                raise OSError('taskkill unavailable on trusted PATH')
            subprocess.run([taskkill, '/PID', str(process.pid), '/T', '/F'],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            pass
        if process.poll() is None:
            process.kill()
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    process.wait(timeout=10)


def scan(args):
    scanner = scanner_executable()
    if not scanner:
        raise RuntimeError('Gitleaks unavailable; scan not executed')
    seconds = scan_timeout()
    environment = scanner_environment()
    with subprocess.Popen([scanner, *args, '--redact', '--no-banner'], env=environment,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                          start_new_session=sys.platform != 'win32') as process:
        try:
            result = process.wait(timeout=seconds)
        except subprocess.TimeoutExpired:
            stop_scanner(process)
            raise RuntimeError(
                f'Gitleaks timed out after {seconds}s; scan incomplete, operation blocked. '
                'Retry the same command; for long histories set '
                'PROJECT_PROTECTION_SCAN_TIMEOUT=300 (maximum 600s). Scanner output suppressed.'
            ) from None
    if result:
        raise RuntimeError('Secret scan failed or found a secret; details suppressed')


def main():
    mode = sys.argv[1]
    if mode == 'pre-commit':
        if git('symbolic-ref', '--quiet', '--short', 'HEAD') == 'main':
            raise RuntimeError('Ordinary commits on main are blocked; create a feature branch')
        scan(['git', '--pre-commit', '--staged'])
    elif mode == 'pre-push':
        updates = [line.split() for line in sys.stdin if line.strip()]
        if any(len(row) != 4 for row in updates):
            raise RuntimeError('Invalid pre-push input')
        # Check every destination before scanning; deletion is also an update to main.
        if any(row[2] == 'refs/heads/main' for row in updates):
            raise RuntimeError('Push destination main is blocked (including deletion)')
        for _, local, _, remote in updates:
            if set(local) == {'0'}:
                continue
            revision = local if set(remote) == {'0'} else f'{remote}..{local}'
            scan(['git', '--log-opts=' + revision])
    else:
        raise RuntimeError('Unknown hook')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (RuntimeError, subprocess.CalledProcessError, OSError) as error:
        print('project-protection: ' + str(error), file=sys.stderr)
        sys.exit(1)
