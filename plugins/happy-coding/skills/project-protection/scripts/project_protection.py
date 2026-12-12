"""Detect, plan, explicitly apply, and diagnose local project protection."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import runpy
import shutil
import stat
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
GLOBAL_ENTRY = 'b234d804efc54f77621e332039ff5ff99b2f64a566c9edfc6fb16755b59920f5'
GLOBAL_DISPATCH_DIGESTS = {
    'dispatch': '6276f1d6b486a8423fa1b7a84ff2e9d8c2c7f040391bb35d219d3c9e18356779',
    'pre-commit': GLOBAL_ENTRY,
    'pre-push': GLOBAL_ENTRY,
}
DELEGATED_EVENTS = ('pre-commit', 'pre-push')
DISPATCH_MARKER = 'global-dispatch-active'
DISPATCH_ENABLED = b'active\n'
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
    if path.is_symlink():
        return True
    if hasattr(path, 'is_junction'):
        return path.is_junction()
    if sys.platform == 'win32':
        try:
            return path.lstat().st_reparse_tag == stat.IO_REPARSE_TAG_MOUNT_POINT
        except FileNotFoundError:
            pass
    return False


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


def approval_state(state: dict) -> dict:
    """Exclude only the display-only stack labels from approval and activation checks."""
    return {key: value for key, value in state.items() if key != 'technologies'}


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



def global_dispatch_directory(root: Path, state: dict) -> Path:
    if not state['repository']:
        raise RuntimeError('Global dispatch requires an existing Git repository')
    config = subprocess.run(
        [git_executable(root), '-C', str(root), 'config', '--show-scope', '--show-origin',
         '--get-all', 'core.hooksPath'],
        capture_output=True, text=True, encoding='utf-8', timeout=10,
    )
    record, newline, rest = config.stdout.partition('\n')
    actual_path = record.rpartition('\t')[2]
    if (config.returncode or not newline or rest or not record.startswith('global\tfile:')
            or record.removeprefix('global\t') != state['hooks_config']
            or actual_path != state['hooks_path']):
        raise RuntimeError('Global dispatch requires exactly one file-backed global core.hooksPath')
    directory = Path(state['hooks_path'] or '')
    if not directory.is_absolute() or linked_ancestor(directory) or not directory.is_dir():
        raise RuntimeError('Global hooks directory must be an absolute directory without symlinks/junctions')
    worktrees = {root, *(Path(path).resolve() for path in state['worktrees'])}
    if any(directory.resolve().is_relative_to(worktree) for worktree in worktrees):
        raise RuntimeError('Global hooks directory is inside a worktree')
    for name, digest in GLOBAL_DISPATCH_DIGESTS.items():
        hook = directory / name
        if (linked(hook) or not hook.is_file() or not os.access(hook, os.X_OK)
                or hashlib.sha256(hook.read_bytes()).hexdigest() != digest):
            raise RuntimeError(f'Unrecognized global hook dispatcher asset: {name}')
    return directory


def delegate_script(bundle: Path, event: str) -> bytes:
    return (
        '#!/bin/sh\n'
        'base="$' f'{{0%/*}}/../project-protection/{bundle.name}"\n'
        f'if ! test -f "$base/{DISPATCH_MARKER}" || '
        f'! IFS= read -r activation <"$base/{DISPATCH_MARKER}" || test "$activation" != active; then\n'
        '    printf "%s\\n" "Project Protection: global dispatch is not active; inspect the plan." >&2\n'
        '    exit 1\n'
        'fi\n'
        f'exec "$base/hooks/{event}" "$@"\n'
    ).encode()


def plan_delegates(root: Path, state: dict, bundle: Path, changes: list, conflicts: list) -> dict:
    report = {'directory': None, 'active': False}
    try:
        directory = global_dispatch_directory(root, state)
    except (OSError, RuntimeError) as error:
        conflicts.append(str(error))
        return report
    report['directory'] = str(directory)
    marker = bundle / DISPATCH_MARKER
    marked = os.path.lexists(marker)
    if linked_ancestor(marker) or (marked and (not marker.is_file() or marker.read_bytes() != DISPATCH_ENABLED)):
        conflicts.append('Invalid global dispatch activation marker; reconcile manually')
    elif not marked and len(state['worktrees']) > 1:
        conflicts.append('Global dispatch activation would affect multiple worktrees; '
                         'review the shared hooks in each listed worktree before replanning')
    destination = Path(state['common_directory']) / 'hooks'
    if linked_ancestor(destination) or (destination.exists() and not destination.is_dir()):
        conflicts.append('Repository hooks directory is not a trusted directory')
        return report
    for event in DELEGATED_EVENTS:
        path = destination / event
        content = delegate_script(bundle, event)
        if linked(path):
            conflicts.append(f'{event}: repository delegate is a symlink/junction')
        elif path.exists():
            if not path.is_file() or path.read_bytes() != content or not os.access(path, os.X_OK):
                conflicts.append(f'{event}: existing repository hook must be preserved')
        elif marked:
            conflicts.append(f'{event}: active repository delegate is missing')
        else:
            changes.append({'path': str(path), 'content': content.decode()})
    if not marked:
        changes.append({'operation': 'activate verified repository delegates', 'marker': str(marker)})
    report['active'] = marked and not conflicts
    return report


def activate_delegates(root: Path, proposal: dict) -> None:
    bundle = Path(proposal['trusted_bundle'])
    scanner = scanner_status(root, bundle)
    if scanner['status'] != 'ready':
        raise RuntimeError(scanner.get('reason', 'Gitleaks is not ready; global dispatch was not activated'))
    remaining = plan(root, via_global_dispatch=True)
    expected = approval_state(proposal['detected'])
    expected['legacy_hooks'] = sorted(set(expected['legacy_hooks']).union(DELEGATED_EVENTS))
    destination = remaining['global_dispatch']
    if (remaining['conflicts'] or any('path' in item for item in remaining['changes'])
            or expected != approval_state(remaining['detected'])
            or destination['directory'] != proposal['global_dispatch']['directory']):
        raise RuntimeError('Hooks or Git configuration changed; global dispatch was not activated')
    if destination['active']:
        return
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=bundle.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(DISPATCH_ENABLED)
        if linked_ancestor(bundle):
            raise RuntimeError('Trusted bundle changed; global dispatch was not activated')
        os.link(temporary, bundle / DISPATCH_MARKER)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def plan(
    root: Path, initialize: bool = False, migrate_legacy: bool = False, *, via_global_dispatch: bool = False,
) -> dict:
    root = root.resolve()
    if via_global_dispatch and any(os.environ.get(key) for key in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_COMMON_DIR')):
        raise RuntimeError('Global dispatch requires an explicit checkout without Git directory overrides')
    state = inventory(root)
    conflicts = []
    changes = []
    if not state['repository'] and not initialize:
        conflicts.append('not a repository: explicit --init required')
    if state['config_includes']:
        conflicts.append('Git config includes may activate branch/worktree hooksPath overrides; '
                         'review the listed config_includes with the owner before replanning')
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
    if not via_global_dispatch and migrate_legacy and not legacy:
        conflicts.append('--migrate-legacy requires the single local v1 .githooks setting')
    if via_global_dispatch:
        if initialize or migrate_legacy:
            conflicts.append('Global dispatch cannot be combined with --init or --migrate-legacy')
    elif legacy and migrate_legacy:
        conflicts.extend(legacy_conflicts(root))
    elif previous_active:
        conflicts.extend(previous_bundle_conflicts(previous))
    elif config and (not local_only or state['hooks_path'] != hooks_path):
        conflicts.append('existing hooksPath: reconcile manually; v1 requires explicit --migrate-legacy')
    activation = not via_global_dispatch and state['hooks_path'] != hooks_path
    if activation and len(state['worktrees']) > 1:
        conflicts.append('activation would change shared worktree configuration; '
                         'review core.hooksPath in each listed worktree before replanning')
    if not via_global_dispatch and state['legacy_hooks']:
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
                if via_global_dispatch:
                    allowed.add(DISPATCH_MARKER)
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
    global_dispatch = plan_delegates(root, state, bundle, changes, conflicts) if via_global_dispatch else None
    body = {'target': str(root), 'detected': state, 'trusted_bundle': str(bundle),
            'migrate_legacy': migrate_legacy, 'changes': changes, 'conflicts': conflicts,
            'scanner': {
                'candidate': scanner, 'managed': managed,
                'minimum_version': '.'.join(map(str, SCANNER['MINIMUM_GITLEAKS'])),
                'download_if_needed': None if managed else release,
                'install_directory': str(tools),
            }}
    if via_global_dispatch:
        body['global_dispatch'] = global_dispatch
    elif previous_active:
        body['previous_bundle'] = str(previous)
    if legacy and migrate_legacy:
        body['legacy_files'] = 'preserved, not executed or chained; remove separately after review'
    approval = {**body, 'detected': approval_state(state)}
    body['plan_hash'] = hashlib.sha256(json.dumps(approval, sort_keys=True).encode()).hexdigest()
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
        if approval_state(current) != approval_state(expected):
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


def apply(
    root: Path, approved_hash: str, initialize: bool = False, migrate_legacy: bool = False,
    *, via_global_dispatch: bool = False,
) -> dict:
    root = root.resolve()
    proposal = plan(root, initialize, migrate_legacy, via_global_dispatch=via_global_dispatch)
    if proposal['conflicts'] or proposal['plan_hash'] != approved_hash:
        raise RuntimeError('Conflicting or changed plan; inspect and approve a fresh plan')
    bundle = Path(proposal['trusted_bundle'])
    scanner_files = prepare_scanner(root, bundle, proposal)
    fresh = plan(root, initialize, migrate_legacy, via_global_dispatch=via_global_dispatch)
    if fresh['plan_hash'] != approved_hash:
        raise RuntimeError('Plan changed during Gitleaks preparation; inspect and approve a fresh plan')
    if not proposal['detected']['repository']:
        git(root, 'init', '--template=', '-b', 'main')
    if scanner_files is not None:
        install_scanner(bundle, proposal['scanner']['download_if_needed'], scanner_files)
    expected = inventory(root) if not proposal['detected']['repository'] else proposal['detected']
    for change in proposal['changes']:
        if 'path' in change:
            path = Path(change['path'])
            if via_global_dispatch and linked_ancestor(path):
                raise RuntimeError('Planned asset became a symlink/junction; global dispatch was not activated')
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as stream:
                stream.write(change['content'].encode())
            if path.parent.name == 'hooks':
                path.chmod(0o755)
    if via_global_dispatch:
        activate_delegates(root, proposal)
    elif proposal['detected']['hooks_path'] != (bundle / 'hooks').as_posix():
        activate_hooks(root, expected, migrate_legacy)
    return doctor(root, via_global_dispatch=via_global_dispatch)


def doctor(root: Path, *, via_global_dispatch: bool = False) -> dict:
    root = root.resolve()
    proposal = plan(root, via_global_dispatch=via_global_dispatch)
    runtime = 'python' if sys.platform == 'win32' else 'python3'
    scanner = scanner_status(root, Path(proposal['trusted_bundle']))
    tools = {runtime: bool(shutil.which(runtime)), 'gitleaks': scanner['status'] == 'ready'}
    report = {'target': str(root), 'applicability': proposal['detected'],
            'local_configuration': 'pass' if not proposal['changes'] and not proposal['conflicts'] else 'fail',
            'conflicts': proposal['conflicts'],
            'missing_files': [x['path'] for x in proposal['changes'] if 'path' in x],
            'tools': tools, 'scanner': scanner, 'secret_scan': 'not_run',
            'local_validation': 'not_run',
            'remote_protection': 'unverified' if proposal['detected']['remotes'] else 'remote_not_created'}
    if via_global_dispatch:
        report['global_dispatch'] = proposal['global_dispatch']
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['plan', 'bootstrap', 'doctor'])
    parser.add_argument('target', type=Path)
    parser.add_argument('--init', action='store_true', help='Include git init for a local folder')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--migrate-legacy', action='store_true', help='Explicitly replace the known v1 local setting')
    mode.add_argument('--via-global-dispatch', action='store_true', help='Use the verified global main-push dispatcher')
    parser.add_argument('--apply', metavar='PLAN_HASH', help='Required for bootstrap only')
    args = parser.parse_args()
    if args.command == 'bootstrap' and not args.apply:
        parser.error('bootstrap requires --apply PLAN_HASH')
    if args.command != 'bootstrap' and args.apply is not None:
        parser.error('--apply is only valid with bootstrap')
    root = args.target.resolve()
    try:
        if args.command == 'doctor':
            if args.init or args.migrate_legacy:
                parser.error('doctor is read-only')
            result = doctor(root, via_global_dispatch=args.via_global_dispatch)
        elif args.command == 'bootstrap':
            result = apply(
                root, args.apply, args.init, args.migrate_legacy, via_global_dispatch=args.via_global_dispatch,
            )
        else:
            result = plan(
                root, args.init, args.migrate_legacy, via_global_dispatch=args.via_global_dispatch,
            )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as error:
        print(json.dumps({'status': 'unverified', 'reason': str(error)}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
