"""Detect, plan, explicitly apply, and diagnose local project protection."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import runpy
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile
from pathlib import Path
from urllib.request import urlopen

ASSETS = Path(__file__).resolve().parents[1] / 'assets'
SCANNER = runpy.run_path(str(ASSETS / 'guard.py'))
PREVIOUS_BUNDLE = 'b0dacd51e14a75c9a4bc6f9983efc87da0338f266fe556be31de4f3c063920d8'
PREVIOUS_DIGESTS = {
    'manifest.json': PREVIOUS_BUNDLE,
    'guard.py': '8c6614ef203402482bbb90075bfae3ea420d241d8bde8fadc6a340b1d08941b3',
    'hooks/pre-commit': '969f958fb49396e25f8c2eddffb84e50ded157ce1495022fd0358f0619a334fa',
    'hooks/pre-push': 'eafa4d746f98a5239f012d036eb5469e68286f5a2295767db9e040200f6fd83c',
}
# Pinned to the shipped v1 assets (PR #67); a checkout's manifest is not authority.
LEGACY_DIGESTS = {
    '.project-protection/guard.py': '0ed835a84f1b26fd292a91b933d0af838402dde046a71a657fdaf8953fe5db41',
    '.githooks/pre-commit': '31e30f88c46a47c6cae48af643f78cc25031f87b3ca3873bf34bcc86159b7a0a',
    '.githooks/pre-push': '411de5bf810cbc5b7561a5bc2326e8d3bc064dad17f1d8daf05aa9d4f4780fe7',
}


def linked(path: Path) -> bool:
    return path.is_symlink() or (hasattr(path, 'is_junction') and path.is_junction())


def linked_ancestor(path: Path) -> bool:
    return any(linked(p) for p in (path, *path.parents))


def git_executable(root: Path) -> str:
    """Keep even read-only diagnosis from executing a checkout's Windows git.exe."""
    excluded = (root.resolve(), Path.cwd().resolve())
    suffixes = ('.exe', '.com') if sys.platform == 'win32' else ('',)
    for entry in os.get_exec_path():
        directory = Path(entry)
        if not directory.is_absolute() or any(directory.resolve().is_relative_to(path) for path in excluded):
            continue
        for suffix in suffixes:
            candidate = directory / ('git' + suffix)
            if candidate.is_file() and os.access(candidate, os.X_OK):
                if not any(candidate.resolve().is_relative_to(path) for path in excluded):
                    return str(candidate)
    raise RuntimeError('Git unavailable on trusted PATH outside the target checkout')


def git(root: Path, *args: str) -> str:
    result = subprocess.run([git_executable(root), '-C', str(root), *args], capture_output=True,
                            text=True, encoding='utf-8', timeout=10)
    if result.returncode:
        raise RuntimeError('Git inspection failed: ' + ' '.join(args))
    return result.stdout.strip()


def inventory(root: Path) -> dict:
    root = root.resolve()
    repository = subprocess.run([git_executable(root), '-C', str(root), 'rev-parse', '--show-toplevel'],
                                capture_output=True, text=True, encoding='utf-8', timeout=10)
    is_repo = repository.returncode == 0
    if is_repo and Path(repository.stdout.strip()).resolve() != root:
        raise RuntimeError('Target must be the repository root, not a nested folder')
    config = subprocess.run([git_executable(root), '-C', str(root), 'config', '--show-origin', '--get-all',
                             'core.hooksPath'], capture_output=True, text=True, encoding='utf-8', timeout=10)
    if config.returncode not in (0, 1):
        raise RuntimeError('Cannot inspect hooksPath')
    result = {'repository': is_repo, 'hooks_config': config.stdout.strip(),
              'hooks_path': git(root, 'config', '--get', 'core.hooksPath') if config.returncode == 0 else None,
              'remotes': git(root, 'remote').splitlines() if is_repo else [],
              'technologies': [label for file, label in [('package.json', 'typescript'),
                               ('Cargo.toml', 'rust'), ('pyproject.toml', 'python')]
                               if (root / file).exists()]}
    includes = subprocess.run(
        [git_executable(root), '-C', str(root), 'config', '--show-origin', '--get-regexp',
         r'^(include|includeif\..*)\.path$'],
        capture_output=True, text=True, encoding='utf-8', timeout=10)
    if includes.returncode not in (0, 1):
        raise RuntimeError('Cannot inspect Git config includes')
    result['config_includes'] = includes.stdout.strip()
    result['legacy_hooks'] = []
    result['worktrees'] = []
    result['common_directory'] = None
    result['config_symlinks'] = []
    if is_repo:
        common = git(root, 'rev-parse', '--path-format=absolute', '--git-common-dir')
        result['common_directory'] = common
        git_directory = Path(git(root, 'rev-parse', '--absolute-git-dir'))
        configs = (Path(common) / 'config', git_directory / 'config.worktree')
        result['config_symlinks'] = sorted({str(p) for config in configs
                                            for p in (config, *config.parents) if linked(p)})
        result['worktrees'] = [entry.removeprefix('worktree ') for entry in
                               git(root, 'worktree', 'list', '--porcelain', '-z').split('\0')
                               if entry.startswith('worktree ')]
        directory = Path(common) / 'hooks'
        result['legacy_hooks'] = sorted(
            p.name for p in directory.iterdir()
            if (p.is_file() or p.is_symlink()) and not p.name.endswith('.sample')
        ) if directory.exists() else []
    return result


def desired() -> dict[str, bytes]:
    """Only these trusted package assets are installed, never target checkout code."""
    files = {'guard.py': (ASSETS / 'guard.py').read_bytes(),
             'hooks/pre-commit': (ASSETS / 'hooks/pre-commit').read_bytes(),
             'hooks/pre-push': (ASSETS / 'hooks/pre-push').read_bytes()}
    files['manifest.json'] = json.dumps(
        {name: hashlib.sha256(content).hexdigest() for name, content in files.items()},
        sort_keys=True).encode()
    return files


def bundle_directory(root: Path, state: dict) -> Path:
    common = Path(state['common_directory']) if state['repository'] else root / '.git'
    version = hashlib.sha256(desired()['manifest.json']).hexdigest()
    return common / 'project-protection' / version


def legacy_conflicts(root: Path) -> list[str]:
    """Allow explicit migration only of byte-for-byte known v1 installations."""
    conflicts = []
    digests = {**LEGACY_DIGESTS, '.project-protection/manifest.json': hashlib.sha256(
        json.dumps(LEGACY_DIGESTS, sort_keys=True).encode()).hexdigest()}
    for name, digest in digests.items():
        path = root / name
        if linked_ancestor(path) or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            conflicts.append(name + ': unknown legacy content; reconcile manually without executing it')
    for directory, allowed in (('.githooks', {'pre-commit', 'pre-push'}),
                               ('.project-protection', {'guard.py', 'manifest.json'})):
        path = root / directory
        if path.is_dir() and not linked_ancestor(path):
            if any(p.name not in allowed for p in path.iterdir()):
                conflicts.append(directory + ': additional legacy files; reconcile manually')
    return conflicts


def previous_bundle_conflicts(bundle: Path) -> list[str]:
    if linked_ancestor(bundle):
        return ['previous trusted bundle uses a symlink/junction; reconcile manually']
    allowed = set(PREVIOUS_DIGESTS) | {'hooks'}
    if any(path.relative_to(bundle).as_posix() not in allowed for path in bundle.rglob('*')):
        return ['previous trusted bundle has unmanaged entries; reconcile manually']
    for name, digest in PREVIOUS_DIGESTS.items():
        path = bundle / name
        if linked_ancestor(path) or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            return ['previous trusted bundle content changed; reconcile manually']
    return []


def scanner_status(root: Path, bundle: Path) -> dict:
    path = None
    try:
        path = SCANNER['scanner_executable'](root, bundle / 'tools')
        if path is None:
            return {'status': 'missing', 'path': None, 'version': None}
        version = SCANNER['scanner_version'](path, root)
    except (OSError, RuntimeError) as error:
        return {'status': 'error', 'path': path, 'version': None, 'reason': str(error)}
    return {
        'status': 'ready' if version >= SCANNER['MINIMUM_GITLEAKS'] else 'outdated',
        'path': path,
        'version': '.'.join(map(str, version)),
    }


def download_scanner(release: dict) -> dict[str, bytes]:
    deadline = time.monotonic() + 60
    try:
        archive = bytearray()
        with urlopen(release['url'], timeout=10) as response:
            while chunk := response.read(64 * 1024):
                archive.extend(chunk)
                if len(archive) > 16 * 1024 * 1024 or time.monotonic() > deadline:
                    raise RuntimeError('Gitleaks download exceeded the size or time limit')
    except OSError as error:
        raise RuntimeError('Could not download official Gitleaks; check network access') from error
    if hashlib.sha256(archive).hexdigest() != release['archive_sha256']:
        raise RuntimeError('Gitleaks archive checksum mismatch')
    name = release['name']
    source = io.BytesIO(archive)
    files = {}
    members = {name: 32 * 1024 * 1024, 'LICENSE': 16 * 1024}
    if release['url'].endswith('.zip'):
        with zipfile.ZipFile(source) as zipped:
            for filename, limit in members.items():
                member = zipped.getinfo(filename)
                if member.is_dir() or member.file_size > limit:
                    raise RuntimeError('Invalid Gitleaks archive member')
                files[filename] = zipped.read(member)
    else:
        with tarfile.open(fileobj=source, mode='r:gz') as compressed:
            for filename, limit in members.items():
                member = compressed.getmember(filename)
                if not member.isfile() or member.size > limit:
                    raise RuntimeError('Invalid Gitleaks archive member')
                stream = compressed.extractfile(member)
                if stream is None:
                    raise RuntimeError('Missing Gitleaks archive member')
                with stream:
                    files[filename] = stream.read()
    if hashlib.sha256(files[name]).hexdigest() != release['executable_sha256']:
        raise RuntimeError('Gitleaks executable checksum mismatch')
    return files


def prepare_scanner(root: Path, bundle: Path, proposal: dict) -> dict[str, bytes] | None:
    scanner = scanner_status(root, bundle)
    if scanner['status'] == 'ready':
        return None
    if scanner['status'] == 'error':
        raise RuntimeError(scanner['reason'])
    release = proposal['scanner']['download_if_needed']
    if release is None:
        raise RuntimeError('Gitleaks 8.24+ is required; no managed release is available for this platform')
    files = download_scanner(release)
    with tempfile.TemporaryDirectory(prefix='project-protection-gitleaks-') as staging:
        path = Path(staging) / release['name']
        path.write_bytes(files[release['name']])
        path.chmod(0o755)
        version = SCANNER['scanner_version'](str(path), root)
        if '.'.join(map(str, version)) != release['version']:
            raise RuntimeError('Unexpected managed Gitleaks version')
    return files


def install_scanner(bundle: Path, release: dict, files: dict[str, bytes]) -> None:
    directory = bundle / 'tools'
    if linked_ancestor(directory):
        raise RuntimeError('Managed Gitleaks destination became a symlink/junction')
    directory.mkdir(parents=True)
    path = directory / release['name']
    marker = bundle / 'managed-gitleaks'
    temporary = None
    marker_created = False
    license_created = False
    notice = directory / 'LICENSE'
    try:
        with tempfile.NamedTemporaryFile(dir=directory, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(files[release['name']])
        temporary.chmod(0o755)
        with marker.open('xb'):
            marker_created = True
        with notice.open('xb') as stream:
            license_created = True
            stream.write(files['LICENSE'])
        os.link(temporary, path)
    except OSError:
        if license_created:
            notice.unlink()
        if marker_created:
            marker.unlink()
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        try:
            directory.rmdir()
        except OSError:
            pass
        raise
    else:
        temporary.unlink()


def plan(root: Path, initialize: bool = False, migrate_legacy: bool = False) -> dict:
    root = root.resolve()
    state = inventory(root)
    conflicts = []
    changes = []
    if not state['repository'] and not initialize:
        conflicts.append('not a repository: explicit --init required')
    if state['config_includes']:
        conflicts.append('Git config includes may activate branch/worktree hooksPath overrides: reconcile manually')
    if state['config_symlinks']:
        conflicts.append('Git config or ancestor is a symlink/junction: reconcile manually')
    bundle = bundle_directory(root, state)
    hooks_path = (bundle / 'hooks').as_posix()
    config = state['hooks_config']
    local_config = subprocess.run(
        [git_executable(root), '-C', str(root), 'config', '--local', '--show-origin', '--get-all', 'core.hooksPath'],
        capture_output=True, text=True, encoding='utf-8', timeout=10).stdout.strip() if state['repository'] else ''
    local_only = bool(config) and len(config.splitlines()) == 1 and config == local_config
    legacy = state['hooks_path'] == '.githooks' and local_only
    previous = bundle.parent / PREVIOUS_BUNDLE
    previous_active = local_only and state['hooks_path'] == (previous / 'hooks').as_posix()
    if migrate_legacy and not legacy:
        conflicts.append('--migrate-legacy requires the single local v1 .githooks setting')
    if legacy and migrate_legacy:
        conflicts.extend(legacy_conflicts(root))
    elif previous_active:
        conflicts.extend(previous_bundle_conflicts(previous))
    elif config and (not local_only or state['hooks_path'] != hooks_path):
        conflicts.append('existing hooksPath: reconcile manually; v1 requires explicit --migrate-legacy')
    activation = state['hooks_path'] != hooks_path
    if activation and len(state['worktrees']) > 1:
        conflicts.append('activation would change shared worktree configuration: reconcile manually')
    if state['legacy_hooks']:
        conflicts.append('existing Git hooks: reconcile manually')
    # A separate Git directory inside a trackable checkout is not a trusted store.
    common = bundle.parent.parent
    # Git may list the metadata path as the primary worktree for --separate-git-dir.
    worktrees = {root, *(Path(path) for path in state['worktrees'] if Path(path) != common)}
    for worktree in worktrees:
        relative = common.relative_to(worktree) if common.is_relative_to(worktree) else None
        if relative is not None and (not relative.parts or relative.parts[0].lower() != '.git'):
            conflicts.append('Git common directory is inside a trackable worktree: reconcile manually')
    files = desired()
    tools = bundle / 'tools'
    managed = os.path.lexists(tools) or os.path.lexists(bundle / 'managed-gitleaks')
    release = SCANNER['gitleaks_release']()
    scanner = None
    if not linked_ancestor(bundle):
        try:
            scanner = SCANNER['scanner_executable'](root, tools)
        except (RuntimeError, OSError) as error:
            conflicts.append(str(error))
    if linked_ancestor(bundle):
        conflicts.append('trusted bundle or ancestor is a symlink/junction')
    else:
        if bundle.exists():
            if not bundle.is_dir():
                conflicts.append('trusted bundle is not a directory')
            else:
                allowed = set(files) | {'hooks'}
                if managed and release:
                    allowed.update({'managed-gitleaks', 'tools', 'tools/LICENSE', f"tools/{release['name']}"})
                for path in bundle.rglob('*'):
                    if path.relative_to(bundle).as_posix() not in allowed:
                        conflicts.append('unmanaged trusted bundle entry: ' + str(path))
        for name, content in files.items():
            path = bundle / name
            if linked_ancestor(path):
                conflicts.append(name + ': symlink/junction')
            elif path.exists():
                if not path.is_file() or path.read_bytes() != content:
                    conflicts.append(name + ': unmanaged or modified trusted content')
                elif name.startswith('hooks/') and not os.access(path, os.X_OK):
                    conflicts.append(name + ': not executable')
            else:
                changes.append({'path': str(path), 'content': content.decode()})
    if not state['repository']:
        changes.insert(0, {'operation': 'git init --template= -b main (do not copy template hooks)'})
    if activation:
        changes.append({'operation': 'git config --local core.hooksPath', 'value': hooks_path})
    body = {'target': str(root), 'detected': state, 'trusted_bundle': str(bundle),
            'migrate_legacy': migrate_legacy, 'changes': changes, 'conflicts': conflicts,
            'scanner': {
                'candidate': scanner, 'managed': managed,
                'minimum_version': '.'.join(map(str, SCANNER['MINIMUM_GITLEAKS'])),
                'download_if_needed': None if managed else release,
                'install_directory': str(tools),
            }}
    if previous_active:
        body['previous_bundle'] = str(previous)
    if legacy and migrate_legacy:
        body['legacy_files'] = 'preserved, not executed or chained; remove separately after review'
    body['plan_hash'] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    return body


def activate_hooks(root: Path, expected: dict, migrate_legacy: bool = False) -> None:
    """Use Git's config lock protocol; never replace a concurrent setting."""
    config = Path(expected['common_directory']) / 'config'
    lock = config.with_name('config.lock')
    if linked_ancestor(config):
        raise RuntimeError('Git config or ancestor became a symlink')
    # Exclusive creation also rejects an existing symlink or another Git writer.
    descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    owned_identity = (os.fstat(descriptor).st_dev, os.fstat(descriptor).st_ino)
    consumed = False
    try:
        with os.fdopen(descriptor, 'wb') as stream:
            original = config.read_bytes()
            stream.write(original)
        current = inventory(root)
        if current != expected:
            raise RuntimeError('Git state changed during apply; configuration preserved')
        remaining = plan(root, migrate_legacy=migrate_legacy)
        if remaining['conflicts'] or any('path' in change for change in remaining['changes']):
            raise RuntimeError('Assets changed during apply; configuration preserved')
        scanner = scanner_status(root, Path(remaining['trusted_bundle']))
        if scanner['status'] != 'ready':
            raise RuntimeError(scanner.get('reason', 'Gitleaks is not ready; Git configuration preserved'))
        git(root, 'config', '--file', str(lock), 'core.hooksPath',
            (Path(remaining['trusted_bundle']) / 'hooks').as_posix())
        owned_identity = (lock.lstat().st_dev, lock.lstat().st_ino)
        if linked_ancestor(config) or config.read_bytes() != original:
            raise RuntimeError('Git config changed during apply; configuration preserved')
        lock.chmod(config.stat().st_mode & 0o777)
        os.replace(lock, config)
        consumed = True
    finally:
        if not consumed:
            try:
                remaining = lock.lstat()
            except FileNotFoundError:
                pass
            else:
                if (remaining.st_dev, remaining.st_ino) == owned_identity:
                    lock.unlink()


def apply(root: Path, approved_hash: str, initialize: bool = False, migrate_legacy: bool = False) -> dict:
    root = root.resolve()
    proposal = plan(root, initialize, migrate_legacy)
    if proposal['conflicts'] or proposal['plan_hash'] != approved_hash:
        raise RuntimeError('Conflicting or changed plan; inspect and approve a fresh plan')
    bundle = Path(proposal['trusted_bundle'])
    scanner_files = prepare_scanner(root, bundle, proposal)
    if plan(root, initialize, migrate_legacy)['plan_hash'] != approved_hash:
        raise RuntimeError('Plan changed during Gitleaks preparation; inspect and approve a fresh plan')
    if not proposal['detected']['repository']:
        git(root, 'init', '--template=', '-b', 'main')
    if scanner_files is not None:
        install_scanner(bundle, proposal['scanner']['download_if_needed'], scanner_files)
    expected = inventory(root) if not proposal['detected']['repository'] else proposal['detected']
    for change in proposal['changes']:
        if 'path' in change:
            path = Path(change['path'])
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as stream:
                stream.write(change['content'].encode())
            if path.parent.name == 'hooks':
                path.chmod(0o755)
    if proposal['detected']['hooks_path'] != (bundle / 'hooks').as_posix():
        activate_hooks(root, expected, migrate_legacy)
    return doctor(root)


def doctor(root: Path) -> dict:
    root = root.resolve()
    proposal = plan(root)
    runtime = 'python' if sys.platform == 'win32' else 'python3'
    scanner = scanner_status(root, Path(proposal['trusted_bundle']))
    tools = {runtime: bool(shutil.which(runtime)), 'gitleaks': scanner['status'] == 'ready'}
    return {'target': str(root), 'applicability': proposal['detected'],
            'local_configuration': 'pass' if not proposal['changes'] and not proposal['conflicts'] else 'fail',
            'conflicts': proposal['conflicts'],
            'missing_files': [x['path'] for x in proposal['changes'] if 'path' in x],
            'tools': tools, 'scanner': scanner, 'secret_scan': 'not_run',
            'local_validation': 'not_run',
            'remote_protection': 'unverified' if proposal['detected']['remotes'] else 'remote_not_created'}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['plan', 'bootstrap', 'doctor'])
    parser.add_argument('target', type=Path)
    parser.add_argument('--init', action='store_true', help='Include git init for a local folder')
    parser.add_argument('--migrate-legacy', action='store_true', help='Explicitly replace the known v1 local setting')
    parser.add_argument('--apply', metavar='PLAN_HASH', help='Apply this reviewed plan only')
    args = parser.parse_args()
    root = args.target.resolve()
    try:
        if args.command == 'doctor':
            if args.apply or args.init or args.migrate_legacy:
                parser.error('doctor is read-only')
            result = doctor(root)
        elif args.apply:
            result = apply(root, args.apply, args.init, args.migrate_legacy)
        else:
            result = plan(root, args.init, args.migrate_legacy)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as error:
        print(json.dumps({'status': 'unverified', 'reason': str(error)}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
