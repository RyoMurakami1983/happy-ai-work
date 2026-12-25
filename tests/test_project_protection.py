"""Acceptance tests use temporary repositories and a deterministic scanner double."""
import hashlib
import importlib.util
import io
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / 'plugins/happy-coding/skills/project-protection'
spec = importlib.util.spec_from_file_location('project_protection', SKILL / 'scripts/project_protection.py')
assert spec and spec.loader
protection = importlib.util.module_from_spec(spec)
spec.loader.exec_module(protection)


GLOBAL_DISPATCH_ENTRY = rb"""#!/bin/sh
exec "${0%/*}/dispatch" "${0##*/}" "$@"
"""
GLOBAL_DISPATCH = (
    rb"""#!/bin/sh
event=$1
shift

if ! common_dir=$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null); then
    # Git can invoke reference-transaction while its repository is being initialized.
    if test "$event" = pre-push; then
        printf '%s\n' 'Git main push guard: unable to resolve the repository Git directory.' >&2
        exit 1
    fi
    common_dir=${GIT_COMMON_DIR:-${GIT_DIR:-}}
    test -n "$common_dir" || exit 0
fi
original_hook="$common_dir/hooks/$event"

if test "$event" = pre-push; then
    # Keep the original bytes and arguments available for the repository hook.
    input=$(mktemp) || exit 1
    trap 'rm -f -- "$input"' EXIT
    trap 'exit 1' HUP INT TERM
    cat >"$input" || exit 1

    while IFS=' ' read -r local_ref local_oid remote_ref remote_oid; do
        if test "$remote_ref" = refs/heads/main; then
"""
    b"            printf '%s\\n' 'Git main push guard: updates to refs/heads/main are blocked. "
    b"Push a feature branch and open a pull request.' >&2\n"
    rb"""            exit 1
        fi
    done <"$input"

    if test -f "$original_hook" && test -x "$original_hook"; then
        "$original_hook" "$@" <"$input"
        exit $?
    fi
    exit 0
fi

if test -f "$original_hook" && test -x "$original_hook"; then
    exec "$original_hook" "$@"
fi

case "$event" in
    push-to-checkout)
        # Git uses this hook instead of its built-in updateInstead behavior.
        cd "$GIT_WORK_TREE" || exit 1
        git update-index -q --ignore-submodules --refresh || exit 1
        git diff-files --quiet --ignore-submodules -- || exit 1
        if git rev-parse --verify --quiet HEAD >/dev/null; then
            base=HEAD
        else
            base=$(git hash-object -t tree --stdin </dev/null) || exit 1
        fi
        git diff-index --quiet --cached --ignore-submodules "$base" -- || exit 1
        exec git read-tree -u -m "$1"
        ;;
    proc-receive|fsmonitor-watchman)
        # These hook protocols need a real handler when selected.
        exit 1
        ;;
esac
exit 0
"""
)


def scanner_result(status, path=None, version=None):
    return {'status': status, 'path': str(path) if path is not None else None, 'version': version}


class FixtureWindowsError(PermissionError):
    def __init__(self, code, message):
        super().__init__(message)
        self.winerror = code


def load_guard():
    guard_spec = importlib.util.spec_from_file_location('guard_fixture', SKILL / 'assets/guard.py')
    assert guard_spec and guard_spec.loader
    guard = importlib.util.module_from_spec(guard_spec)
    guard_spec.loader.exec_module(guard)
    return guard


def integration_scanner() -> Path:
    if explicit := os.environ.get('GITLEAKS_TEST_BINARY'):
        return Path(explicit).resolve(strict=True)
    release = protection.SCANNER['gitleaks_release']()
    candidate = protection.SCANNER['trusted_executable']('gitleaks', ROOT)
    if not release or not candidate:
        raise unittest.SkipTest('no Gitleaks on trusted PATH for this platform')
    binary = Path(candidate)
    with binary.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    if digest != release['executable_sha256']:
        raise unittest.SkipTest('automatic Gitleaks detection requires the pinned executable')
    return binary


def integration_archive() -> Path:
    if explicit := os.environ.get('GITLEAKS_TEST_ARCHIVE'):
        return Path(explicit).resolve(strict=True)
    release = protection.SCANNER['gitleaks_release']()
    if not release:
        raise unittest.SkipTest('no managed Gitleaks release for this platform')
    archive = Path.home() / '.cache' / 'happy-ai-work' / 'gitleaks' / release['url'].rsplit('/', 1)[1]
    if not archive.is_file():
        raise unittest.SkipTest(f'no cached {archive.name}')
    # The production installer verifies both hashes before running the extracted scanner.
    return archive


class ProtectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'repo'
        self.root.mkdir()
        self.bin = Path(self.temp.name) / 'bin'
        self.bin.mkdir()
        self.scanner = self.bin / ('gitleaks.exe' if sys.platform == 'win32' else 'gitleaks')
        self.scanner_script = self.bin / 'scanner_fixture.py'
        self.write_scanner('import os, sys\nsys.exit(int(os.environ.get("SCAN_RESULT", "0")))\n')
        assets = self.bin / 'assets'
        shutil.copytree(SKILL / 'assets', assets)
        # Only the test bundle uses this runner. The installed product has no override.
        harness = ROOT / 'tests/fixtures/project_protection_hook.py'
        (assets / 'guard.py').write_text(
            f'import runpy\nrunpy.run_path({str(harness)!r}, init_globals={{'
            f'"guard_path": {str(SKILL / "assets/guard.py")!r}, '
            f'"scanner_script": {str(self.scanner_script)!r}}}, run_name="__main__")\n',
            encoding='utf-8')
        self.assets_patch = patch.object(protection, 'ASSETS', assets)
        self.assets_patch.start()
        self.addCleanup(self.assets_patch.stop)
        self.scanner_patch = patch.object(
            protection, 'scanner_status', return_value=scanner_result('ready', self.scanner, '8.30.1'))
        self.scanner_patch.start()
        self.addCleanup(self.scanner_patch.stop)
        paths = [str(self.bin), str(Path(sys.executable).parent), os.environ['PATH']]
        if sys.platform == 'win32' and not shutil.which('sh'):
            git_bin = Path(protection.git_executable(self.root)).parent.parent / 'bin'
            if (git_bin / 'sh.exe').is_file():
                paths.append(str(git_bin))
        overrides = {
            'GIT_CONFIG_COUNT': '0',
            'GIT_CONFIG_GLOBAL': str(Path(self.temp.name) / 'global'),
            'GIT_CONFIG_NOSYSTEM': '1',
            'PROJECT_PROTECTION_SCAN_TIMEOUT': '60',
            'PATH': os.pathsep.join(paths),
            'GIT_AUTHOR_NAME': 'Test', 'GIT_AUTHOR_EMAIL': 'test@example.invalid',
            'GIT_COMMITTER_NAME': 'Test', 'GIT_COMMITTER_EMAIL': 'test@example.invalid',
        }
        self.env = patch.dict(os.environ, overrides)
        self.env.start()
        self.addCleanup(self.env.stop)
        os.environ.pop('GIT_CONFIG_PARAMETERS', None)

    def assert_missing_scanner(self):
        empty = Path(self.temp.name) / 'missing-tools'
        empty.mkdir(exist_ok=True)
        guard = load_guard()
        installed_guard = SKILL / 'assets/guard.py'
        with patch.object(protection, 'scanner_status', return_value=scanner_result('missing')):
            report = protection.doctor(self.root)
        self.assertFalse(report['tools']['gitleaks'])
        self.assertEqual(report['scanner']['status'], 'missing')
        with patch.dict(os.environ, {'PATH': str(empty)}), patch.object(guard, 'git', return_value='feature'), \
                patch.object(guard.sys, 'argv', ['guard.py', 'pre-commit']):
            self.assertIsNone(shutil.which('gitleaks'))
            with self.assertRaisesRegex(RuntimeError, 'Gitleaks unavailable'):
                guard.main()
            oid = self.git_oid
            result = subprocess.run([sys.executable, str(installed_guard), 'pre-push'],
                                    cwd=self.root, input=f"HEAD {oid} refs/heads/feature {'0' * 40}\n",
                                    text=True, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 1)
            self.assertIn('Gitleaks unavailable', result.stderr)

    def write_scanner(self, body):
        self.scanner_script.write_text(body, encoding='utf-8')

    def git(self, *args, expected=0, expected_error=None):
        result = subprocess.run(['git', '-C', str(self.root), *args], encoding='utf-8', capture_output=True)
        self.assertEqual(result.returncode, expected, result.stderr)
        if expected_error is not None:
            self.assertIn(expected_error, result.stderr)
        return result.stdout.strip()

    def install(self):
        proposal = protection.plan(self.root, True)
        self.assertEqual(proposal['conflicts'], [])
        return protection.apply(self.root, proposal['plan_hash'], True)

    def bundle(self, root=None):
        return Path(protection.plan(root or self.root)['trusted_bundle'])

    def hook(self, rows, expected=0):
        # Match the absolute forward-slash hooksPath passed by Git for Windows.
        result = subprocess.run(['sh', (self.bundle() / 'hooks/pre-push').as_posix()], cwd=self.root,
                                input=rows, text=True, capture_output=True)
        self.assertEqual(result.returncode, expected, result.stderr)

    def commit(self):
        (self.root / 'file').write_text('ordinary content')
        self.git('add', 'file')
        self.git('commit', '-m', 'test')
        return self.git('rev-parse', 'HEAD')

    def test_new_folder_replay_and_read_only_doctor(self):
        self.assertTrue(protection.plan(self.root)['conflicts'])
        self.assertEqual(self.install()['local_configuration'], 'pass')
        self.assertEqual(protection.plan(self.root)['changes'], [])
        before = {str(p): p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        report = protection.doctor(self.root)
        self.assertEqual(report['remote_protection'], 'remote_not_created')
        self.assertEqual(report['secret_scan'], 'not_run')
        self.assertIn('python' if sys.platform == 'win32' else 'python3', report['tools'])
        self.assertEqual(before, {str(p): p.read_bytes() for p in self.root.rglob('*') if p.is_file()})

    def test_commit_main_denied_feature_allowed_tool_missing_and_dummy_detection(self):
        self.install()
        (self.root / 'file').write_text('ordinary content')
        self.git('add', 'file')
        self.git('commit', '-m', 'denied', expected=1)
        self.git('switch', '-c', 'feature')
        self.git_oid = self.commit()
        self.assert_missing_scanner()
        # Synthetic scanner finding, never an actual credential.
        self.write_scanner('import sys\nsys.exit(1)\n')
        self.git('commit', '--allow-empty', '-m', 'dummy finding', expected=1)

    def test_all_push_destinations_and_deletion(self):
        self.install()
        self.git('switch', '-c', 'feature')
        oid = self.commit()
        zero = '0' * 40
        allowed = f'refs/heads/feature {oid} refs/heads/feature {zero}\n'
        for source in ('refs/heads/feature', 'HEAD', '(delete)'):
            local = zero if source == '(delete)' else oid
            self.hook(f'{source} {local} refs/heads/main {oid}\n', 1)
        self.hook(allowed + f'HEAD {oid} refs/heads/main {zero}\n', 1)
        self.hook(allowed)
        self.hook(f'(delete) {zero} refs/heads/feature {oid}\n')
        self.git('branch', 'main', oid)
        self.git('switch', 'main')
        self.hook(f'HEAD {oid} refs/heads/other {zero}\n')
        with patch.dict(os.environ, {'SCAN_RESULT': '1'}):
            self.hook(allowed, 1)

    def test_conflicts_stale_plan_and_partial(self):
        proposal = protection.plan(self.root, True)
        self.git('init', '-b', 'main')
        with self.assertRaises(RuntimeError):
            protection.apply(self.root, proposal['plan_hash'], True)
        self.install()
        (self.bundle() / 'hooks/pre-push').unlink()
        self.assertEqual(protection.doctor(self.root)['local_configuration'], 'fail')
        proposal = protection.plan(self.root)
        protection.apply(self.root, proposal['plan_hash'])
        (self.bundle() / 'guard.py').write_text('modified')
        self.assertTrue(protection.plan(self.root)['conflicts'])

    def test_cli_rejects_mixed_plan_apply_and_missing_approval(self):
        for command, options in (('plan', ['--apply', 'hash']), ('bootstrap', []),
                                 ('bootstrap', ['--apply', '']), ('doctor', ['--apply', ''])):
            argv = ['project_protection.py', command, str(self.root), *options]
            with self.subTest(command=command, options=options), patch.object(sys, 'argv', argv), \
                    patch.object(sys, 'stderr', io.StringIO()), patch.object(sys, 'stdout', io.StringIO()), \
                    patch.object(protection, 'apply', return_value={}) as apply, \
                    patch.object(protection, 'plan', return_value={}) as plan, \
                    patch.object(protection, 'doctor', return_value={}) as doctor:
                with self.assertRaises(SystemExit) as rejected:
                    protection.main()
                self.assertEqual(rejected.exception.code, 2)
                apply.assert_not_called()
                plan.assert_not_called()
                doctor.assert_not_called()

    def test_cli_plan_and_approved_bootstrap(self):
        def run(command, *options):
            argv = ['project_protection.py', command, str(self.root), '--init', *options]
            with patch.object(sys, 'argv', argv), patch.object(sys, 'stdout', io.StringIO()) as output:
                self.assertEqual(protection.main(), 0)
                return json.loads(output.getvalue())

        proposal = run('plan')
        self.assertFalse((self.root / '.git').exists())
        report = run('bootstrap', '--apply', proposal['plan_hash'])
        self.assertEqual(report['local_configuration'], 'pass')

    def check_technology_changes(self, *, via_global_dispatch):
        proposal = protection.plan(self.root, via_global_dispatch=via_global_dispatch)
        (self.root / 'package.json').write_text('{}')
        updated = protection.plan(self.root, via_global_dispatch=via_global_dispatch)
        self.assertEqual(updated['detected']['technologies'], ['typescript'])
        self.assertEqual(updated['changes'], proposal['changes'])
        self.assertEqual(updated['plan_hash'], proposal['plan_hash'])

        original_open = Path.open
        root = self.root

        def interleaved_open(path, *args, **kwargs):
            if path.name == 'manifest.json' and args == ('xb',):
                (root / 'Cargo.toml').touch()
            return original_open(path, *args, **kwargs)

        with patch.object(Path, 'open', interleaved_open):
            report = protection.apply(self.root, proposal['plan_hash'], via_global_dispatch=via_global_dispatch)
        self.assertEqual(report['local_configuration'], 'pass')
        self.assertEqual(report['applicability']['technologies'], ['typescript', 'rust'])

    def test_technology_changes_do_not_invalidate_approval(self):
        self.git('init', '--template=', '-b', 'main')
        self.check_technology_changes(via_global_dispatch=False)

    def test_global_dispatch_technology_changes_do_not_invalidate_approval(self):
        self.configure_global_dispatch()
        self.check_technology_changes(via_global_dispatch=True)

    def test_global_hooks_and_existing_hooks_are_preserved(self):
        self.git('init', '-b', 'main')
        self.git('config', '--global', 'core.hooksPath', '/unmanaged/hooks')
        self.assertTrue(protection.plan(self.root)['conflicts'])
        self.assertEqual(self.git('config', '--global', '--get', 'core.hooksPath'), '/unmanaged/hooks')
        self.git('config', '--global', '--unset', 'core.hooksPath')
        hook = self.root / '.git/hooks/pre-commit'
        hook.write_text('existing')
        self.assertTrue(protection.plan(self.root)['conflicts'])
        self.assertEqual(hook.read_text(), 'existing')

    def test_worktree_clone_and_remote_are_not_assumed_protected(self):
        self.install()
        self.git('switch', '-c', 'feature')
        self.commit()
        worktree = Path(self.temp.name) / 'worktree'
        self.git('worktree', 'add', '-b', 'other', str(worktree))
        self.assertEqual(protection.plan(worktree)['conflicts'], [])
        self.assertEqual(protection.doctor(worktree)['local_configuration'], 'pass')
        clone = Path(self.temp.name) / 'clone'
        subprocess.run(['git', 'clone', str(self.root), str(clone)], check=True, capture_output=True)
        self.assertEqual(protection.doctor(clone)['local_configuration'], 'fail')
        proposal = protection.plan(clone)
        protection.apply(clone, proposal['plan_hash'])
        self.assertEqual(protection.doctor(clone)['remote_protection'], 'unverified')

    def legacy_installation(self):
        self.git('init', '--template=', '-b', 'main')
        files = {'.project-protection/guard.py': (ROOT / 'tests/fixtures/project-protection-v1/guard.py').read_bytes()}
        for mode in ('pre-commit', 'pre-push'):
            files['.githooks/' + mode] = (
                '#!/bin/sh\nif [ "${OS-}" = Windows_NT ]; then\n  runtime=python\nelse\n'
                '  runtime=python3\nfi\n'
                f'exec "$runtime" "$(git rev-parse --show-toplevel)/.project-protection/guard.py" {mode} "$@"\n'
            ).encode()
        files['.project-protection/manifest.json'] = json.dumps(protection.LEGACY_DIGESTS, sort_keys=True).encode()
        for name, content in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            if name.startswith('.githooks/'):
                path.chmod(0o755)
        self.git('config', '--local', 'core.hooksPath', '.githooks')
        return files

    def test_legacy_migration_is_explicit_and_preserves_tracked_assets(self):
        files = self.legacy_installation()
        self.assertTrue(protection.plan(self.root)['conflicts'])
        self.assertEqual(protection.doctor(self.root)['local_configuration'], 'fail')
        proposal = protection.plan(self.root, migrate_legacy=True)
        self.assertEqual(proposal['conflicts'], [])
        with self.assertRaises(RuntimeError):
            protection.apply(self.root, proposal['plan_hash'])
        report = protection.apply(self.root, proposal['plan_hash'], migrate_legacy=True)
        self.assertEqual(report['local_configuration'], 'pass')
        self.assertEqual({name: (self.root / name).read_bytes() for name in files}, files)
        self.assertNotEqual(self.git('config', '--get', 'core.hooksPath'), '.githooks')
        self.git('switch', '-c', 'feature')
        self.commit()

    def test_legacy_migration_rejects_forged_manifest_and_extra_hooks(self):
        files = self.legacy_installation()
        config = (self.root / '.git/config').read_bytes()
        guard = self.root / '.project-protection/guard.py'
        guard.write_text('raise SystemExit(0)\n')
        # Forging the manifest cannot authorize different executable bytes.
        manifest = self.root / '.project-protection/manifest.json'
        forged = dict(protection.LEGACY_DIGESTS)
        forged['.project-protection/guard.py'] = protection.hashlib.sha256(guard.read_bytes()).hexdigest()
        manifest.write_text(json.dumps(forged, sort_keys=True))
        proposal = protection.plan(self.root, migrate_legacy=True)
        self.assertTrue(proposal['conflicts'])
        with self.assertRaises(RuntimeError):
            protection.apply(self.root, proposal['plan_hash'], migrate_legacy=True)
        self.assertEqual((self.root / '.git/config').read_bytes(), config)
        for name, content in files.items():
            (self.root / name).write_bytes(content)
        extra = self.root / '.githooks/post-checkout'
        extra.write_text('#!/bin/sh\ntouch PWNED\n')
        extra.chmod(0o755)
        self.assertTrue(protection.plan(self.root, migrate_legacy=True)['conflicts'])
        self.assertFalse((self.root / 'PWNED').exists())
        self.assertEqual((self.root / '.git/config').read_bytes(), config)

    def test_previous_trusted_bundle_migrates_only_with_known_bytes(self):
        self.git('init', '--template=', '-b', 'main')
        files = protection.desired()
        files.pop('manifest.json')
        files['guard.py'] += b'\n# previous bundle\n'
        digests = {name: protection.hashlib.sha256(content).hexdigest() for name, content in files.items()}
        files['manifest.json'] = json.dumps(digests, sort_keys=True).encode()
        bundle_id = protection.hashlib.sha256(files['manifest.json']).hexdigest()
        digests['manifest.json'] = bundle_id
        previous = self.bundle().parent / bundle_id
        for name, content in files.items():
            path = previous / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            if name.startswith('hooks/'):
                path.chmod(0o755)
        self.git('config', '--local', 'core.hooksPath', (previous / 'hooks').as_posix())
        config = self.root / '.git/config'
        original_config = config.read_bytes()

        with patch.multiple(protection, PREVIOUS_BUNDLE=bundle_id, PREVIOUS_DIGESTS=digests):
            proposal = protection.plan(self.root)
            self.assertEqual(proposal['conflicts'], [])
            self.assertEqual(Path(proposal['previous_bundle']), previous)
            guard = previous / 'guard.py'
            guard.write_bytes(b'changed guard')
            rejected = protection.plan(self.root)
            self.assertTrue(any('previous trusted bundle' in message for message in rejected['conflicts']))
            with self.assertRaises(RuntimeError):
                protection.apply(self.root, proposal['plan_hash'])
            self.assertEqual(config.read_bytes(), original_config)

            guard.write_bytes(files['guard.py'])
            report = protection.apply(self.root, proposal['plan_hash'])
        self.assertEqual(report['local_configuration'], 'pass')
        self.assertEqual(self.git('config', '--local', '--get', 'core.hooksPath'),
                         (self.bundle() / 'hooks').as_posix())
        self.assertEqual({name: (previous / name).read_bytes() for name in files}, files)

    def test_branch_replacements_and_new_post_checkout_never_execute(self):
        self.install()
        trusted = self.bundle()
        self.git('switch', '-c', 'feature')
        baseline = self.commit()
        self.git('branch', 'clean', baseline)
        for mode in ('pre-commit', 'pre-push', 'post-checkout'):
            path = self.root / '.githooks' / mode
            path.parent.mkdir(exist_ok=True)
            path.write_text('#!/bin/sh\necho ran > PWNED\nexit 0\n')
            path.chmod(0o755)
        guard = self.root / '.project-protection/guard.py'
        guard.parent.mkdir()
        guard.write_text('from pathlib import Path\nPath("PWNED").touch()\n')
        self.git('add', '.githooks', '.project-protection')
        self.git('commit', '-m', 'untrusted tracked replacements')
        self.git('switch', 'clean')
        self.git('switch', 'feature')
        self.assertFalse((self.root / 'PWNED').exists())
        self.git('commit', '--allow-empty', '-m', 'still trusted')
        remote = Path(self.temp.name) / 'bare'
        subprocess.run(['git', 'init', '--bare', '--template=', str(remote)], check=True, capture_output=True)
        self.git('remote', 'add', 'origin', str(remote))
        self.git('push', 'origin', 'HEAD:refs/heads/feature')
        self.git('push', 'origin', 'HEAD:refs/heads/main', expected=1)
        self.git('switch', '-c', 'main')
        self.git('commit', '--allow-empty', '-m', 'main denied', expected=1)
        self.assertFalse((self.root / 'PWNED').exists())
        self.assertEqual(self.bundle(), trusted)
        self.assertEqual(protection.doctor(self.root)['local_configuration'], 'pass')

    def test_linked_worktree_without_assets_keeps_protection(self):
        self.install()
        self.git('switch', '-c', 'feature')
        self.commit()
        linked = Path(self.temp.name) / 'linked space 日本語'
        self.git('worktree', 'add', '-b', 'linked', str(linked))
        self.assertEqual(self.bundle(linked), self.bundle())
        self.assertFalse((linked / '.project-protection').exists())
        self.assertFalse((linked / '.githooks').exists())
        result = subprocess.run(['git', '-C', str(linked), 'commit', '--allow-empty', '-m', 'linked'],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.git('config', 'extensions.worktreeConfig', 'true')
        subprocess.run(['git', '-C', str(linked), 'config', '--worktree', 'core.hooksPath', '.githooks'], check=True)
        self.assertEqual(protection.doctor(linked)['local_configuration'], 'fail')

    def test_trusted_bundle_tampering_and_extra_hook_are_rejected(self):
        self.install()
        for name in ('guard.py', 'manifest.json', 'hooks/pre-commit', 'hooks/post-checkout'):
            with self.subTest(name=name):
                path = self.bundle() / name
                original = path.read_bytes() if path.exists() else None
                path.write_text('unmanaged content')
                proposal = protection.plan(self.root)
                self.assertTrue(proposal['conflicts'])
                self.assertEqual(protection.doctor(self.root)['local_configuration'], 'fail')
                with self.assertRaises(RuntimeError):
                    protection.apply(self.root, proposal['plan_hash'])
                if original is None:
                    path.unlink()
                else:
                    path.write_bytes(original)
        self.assertEqual(protection.doctor(self.root)['local_configuration'], 'pass')

    def test_bundle_symlink_and_windows_junction_detection(self):
        self.git('init', '-b', 'main')
        store = self.bundle().parent
        external = Path(self.temp.name) / 'external'
        external.mkdir()
        store.symlink_to(external, target_is_directory=True)
        proposal = protection.plan(self.root)
        self.assertTrue(proposal['conflicts'])
        with self.assertRaises(RuntimeError):
            protection.apply(self.root, proposal['plan_hash'])
        self.assertEqual(list(external.iterdir()), [])
        store.unlink()
        with patch.object(Path, 'is_junction', lambda path: path == store, create=True):
            self.assertTrue(protection.plan(self.root)['conflicts'])

    def test_asset_change_invalidates_approved_plan(self):
        proposal = protection.plan(self.root, True)
        assets = Path(self.temp.name) / 'assets'
        shutil.copytree(SKILL / 'assets', assets)
        (assets / 'guard.py').write_text('raise SystemExit(0)\n')
        with patch.object(protection, 'ASSETS', assets):
            with self.assertRaises(RuntimeError):
                protection.apply(self.root, proposal['plan_hash'], True)
        self.assertFalse((self.root / '.git').exists())

    def test_inactive_conditional_config_include_is_rejected(self):
        self.git('init', '-b', 'main')
        included = self.root / 'branch-config'
        included.write_text('[core]\n hooksPath = .githooks\n')
        self.git('config', 'includeIf.onbranch:untrusted.path', str(included))
        self.assertTrue(protection.plan(self.root)['conflicts'])
        self.assertIn('includes', ' '.join(protection.plan(self.root)['conflicts']))

    def test_external_git_directory_and_paths_with_spaces(self):
        new_root = self.root.with_name('repo space 日本語')
        self.root.rename(new_root)
        self.root = new_root
        common = Path(self.temp.name) / 'git metadata 日本語'
        self.git('init', '--template=', '-b', 'main', '--separate-git-dir', str(common))
        self.assertEqual(self.install()['local_configuration'], 'pass')
        self.assertTrue(self.bundle().resolve().is_relative_to(common.resolve()))
        self.git('switch', '-c', 'feature')
        self.commit()

    def test_git_directory_inside_trackable_worktree_is_rejected(self):
        self.git('init', '--template=', '-b', 'main', '--separate-git-dir', str(self.root / 'tracked-git'))
        proposal = protection.plan(self.root)
        self.assertIn('trackable worktree', ' '.join(proposal['conflicts']))
        with self.assertRaises(RuntimeError):
            protection.apply(self.root, proposal['plan_hash'])

    def test_python_imports_ignore_checkout_and_pythonpath(self):
        self.install()
        self.git('switch', '-c', 'feature')
        marker = Path(self.temp.name) / 'import-marker'
        for name in ('sitecustomize.py', 'shutil.py', 'subprocess.py'):
            (self.root / name).write_text(f'from pathlib import Path\nPath({str(marker)!r}).touch()\n')
        # main is rejected before the scanner double (a separate Python process).
        self.commit()
        self.git('switch', '-c', 'main')
        with patch.dict(os.environ, {'PYTHONPATH': str(self.root)}):
            self.git('commit', '--allow-empty', '-m', 'main denied', expected=1)
        self.assertFalse(marker.exists())

    def test_executable_search_excludes_checkout_and_relative_path_entries(self):
        guard = load_guard()
        self.scanner.touch()  # Lookup only; contains no executable code.
        self.scanner.chmod(0o755)
        before = Path.cwd()
        try:
            os.chdir(self.root)
            with patch.dict(os.environ, {'PATH': os.pathsep.join([
                '', '.', 'relative-tools', str(self.root), str(self.root / 'bin'), str(self.bin)
            ])}):
                self.assertEqual(guard.trusted_path(), str(self.bin))
                self.assertEqual(Path(guard.trusted_executable('gitleaks')), self.scanner)
        finally:
            os.chdir(before)

    def test_scanner_children_get_explicit_path_without_windows_cwd_search(self):
        guard = load_guard()
        process = Mock()
        process.wait.return_value = 0
        process.__enter__ = Mock(return_value=process)
        process.__exit__ = Mock(return_value=False)
        with patch.object(guard, 'trusted_executable', return_value=str(self.scanner)), \
                patch.object(guard, 'trusted_path', return_value=str(self.bin)), \
                patch.object(guard.subprocess, 'Popen', return_value=process) as popen:
            guard.scan(['git', '--staged'])
        self.assertEqual(popen.call_args.args[0][0], str(self.scanner))
        environment = popen.call_args.kwargs['env']
        self.assertEqual(environment['PATH'], str(self.bin))
        self.assertEqual(environment['NoDefaultCurrentDirectoryInExePath'], '1')

    @unittest.skipUnless(sys.platform == 'win32', 'native Windows executable search regression')
    def test_windows_checkout_executables_cannot_shadow_trusted_tools(self):
        self.install()
        self.git('switch', '-c', 'feature')
        guard = load_guard()
        before = Path.cwd()
        try:
            os.chdir(self.root)
            with patch.dict(os.environ, {'PATH': os.pathsep.join([str(self.root), str(self.bin)])}):
                for name in ('git', 'gitleaks'):
                    for directory in (self.root, self.bin):
                        (directory / (name + '.exe')).touch()  # Inert lookup candidates.
                    self.assertEqual(Path(guard.trusted_executable(name)), self.bin / (name + '.exe'))
        finally:
            os.chdir(before)

    def test_installer_git_lookup_excludes_target_and_current_directory(self):
        external = Path(protection.git_executable(self.root)).resolve()
        before = Path.cwd()
        try:
            os.chdir(self.root)
            with patch.dict(os.environ, {'PATH': os.pathsep.join([
                '', '.', str(self.root), str(external.parent)
            ])}):
                self.assertEqual(Path(protection.git_executable(self.root)).resolve(), external)
        finally:
            os.chdir(before)

    def test_timeout_is_not_pass(self):
        with patch.object(protection.subprocess, 'run', side_effect=subprocess.TimeoutExpired('git', 10)):
            with self.assertRaises(subprocess.TimeoutExpired):
                protection.doctor(self.root)

    def test_extra_hooks_and_initialization_templates(self):
        hooks = self.root / '.githooks'
        hooks.mkdir()
        extra = hooks / 'post-checkout'
        extra.write_text('#!/bin/sh\nexit 1\n')
        extra.chmod(0o755)
        self.assertEqual(protection.plan(self.root, True)['conflicts'], [])
        template = Path(self.temp.name) / 'template/hooks'
        template.mkdir(parents=True)
        (template / 'pre-commit').write_text('unmanaged template')
        self.git('config', '--global', 'init.templateDir', str(template.parent))
        self.assertEqual(self.install()['local_configuration'], 'pass')
        self.assertFalse((self.root / '.git/hooks/pre-commit').exists())

    def configure_global_dispatch(self):
        self.git('init', '--template=', '-b', 'main')
        directory = Path(self.temp.name) / 'main-push-guard'
        directory.mkdir()
        files = {'dispatch': GLOBAL_DISPATCH, 'pre-commit': GLOBAL_DISPATCH_ENTRY,
                 'pre-push': GLOBAL_DISPATCH_ENTRY, 'post-checkout': GLOBAL_DISPATCH_ENTRY}
        for name, content in files.items():
            path = directory / name
            path.write_bytes(content)
            path.chmod(0o755)
        self.git('config', '--global', 'core.hooksPath', directory.as_posix())
        return directory

    def test_global_dispatch_activates_only_requested_repo_hooks(self):
        dispatcher = self.configure_global_dispatch()
        global_config = Path(os.environ['GIT_CONFIG_GLOBAL'])
        config = self.root / '.git/config'
        original_global = global_config.read_bytes()
        original_local = config.read_bytes()
        original_dispatcher = {file.name: file.read_bytes() for file in dispatcher.iterdir()}
        hooks = self.root / '.git/hooks'
        hooks.mkdir(exist_ok=True)
        other_hook = hooks / 'post-checkout'
        other_hook.write_bytes(b'#!/bin/sh\nexit 0\n')
        other_hook.chmod(0o755)
        original_other_hook = other_hook.read_bytes()

        self.assertTrue(protection.plan(self.root)['conflicts'])
        proposal = protection.plan(self.root, via_global_dispatch=True)
        self.assertEqual(proposal['conflicts'], [])
        report = protection.apply(self.root, proposal['plan_hash'], via_global_dispatch=True)
        self.assertEqual(report['local_configuration'], 'pass')
        self.assertEqual(protection.doctor(self.root, via_global_dispatch=True)['local_configuration'], 'pass')
        bundle = Path(proposal['trusted_bundle'])
        self.assertEqual((bundle / 'global-dispatch-active').read_bytes(), b'active\n')
        self.assertTrue((hooks / 'pre-commit').is_file())
        self.assertTrue((hooks / 'pre-push').is_file())
        self.assertEqual(other_hook.read_bytes(), original_other_hook)
        self.assertEqual(config.read_bytes(), original_local)
        self.assertEqual(global_config.read_bytes(), original_global)
        self.assertEqual({file.name: file.read_bytes() for file in dispatcher.iterdir()}, original_dispatcher)

    def test_global_dispatch_refuses_unmanaged_repo_hook(self):
        self.configure_global_dispatch()
        config = self.root / '.git/config'
        original = config.read_bytes()
        hook = self.root / '.git/hooks/pre-commit'
        hook.parent.mkdir(exist_ok=True)
        hook.write_bytes(b'#!/bin/sh\nexit 0\n')
        hook.chmod(0o755)
        original_hook = hook.read_bytes()

        proposal = protection.plan(self.root, via_global_dispatch=True)
        self.assertTrue(proposal['conflicts'])
        with self.assertRaises(RuntimeError):
            protection.apply(self.root, proposal['plan_hash'], via_global_dispatch=True)
        self.assertEqual(config.read_bytes(), original)
        self.assertEqual(hook.read_bytes(), original_hook)
        self.assertFalse((hook.parent / 'pre-push').exists())

    @unittest.skipUnless(sys.platform == 'win32', 'Windows junction integration')
    def test_global_dispatch_refuses_junction_at_repo_hooks(self):
        self.configure_global_dispatch()
        hook_directory = self.root / '.git/hooks'
        outside = Path(self.temp.name) / 'outside-hooks'
        outside.mkdir()
        self.assertEqual(hook_directory.parent.resolve(), (self.root / '.git').resolve())
        self.assertFalse(hook_directory.exists())
        result = subprocess.run(
            ['cmd.exe', '/d', '/c', 'mklink', '/J', str(hook_directory), str(outside)],
            text=True, capture_output=True, timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        try:
            proposal = protection.plan(self.root, via_global_dispatch=True)
            self.assertTrue(any('hooks directory' in error for error in proposal['conflicts']))
            with self.assertRaises(RuntimeError):
                protection.apply(self.root, proposal['plan_hash'], via_global_dispatch=True)
            self.assertEqual(list(outside.iterdir()), [])
        finally:
            hook_directory.rmdir()

    def test_global_dispatch_refuses_changed_global_dispatcher(self):
        dispatcher = self.configure_global_dispatch()
        config = self.root / '.git/config'
        original = config.read_bytes()
        proposal = protection.plan(self.root, via_global_dispatch=True)
        self.assertEqual(proposal['conflicts'], [])

        (dispatcher / 'dispatch').write_bytes(GLOBAL_DISPATCH + b'\n')
        changed = protection.plan(self.root, via_global_dispatch=True)
        self.assertTrue(changed['conflicts'])
        with self.assertRaises(RuntimeError):
            protection.apply(self.root, proposal['plan_hash'], via_global_dispatch=True)
        self.assertEqual(config.read_bytes(), original)
        self.assertFalse((self.root / '.git/hooks/pre-commit').exists())

    def test_global_dispatch_requires_a_fresh_plan_after_hook_inventory_changes(self):
        self.configure_global_dispatch()
        config = self.root / '.git/config'
        original = config.read_bytes()
        proposal = protection.plan(self.root, via_global_dispatch=True)
        hooks = self.root / '.git/hooks'
        hooks.mkdir(exist_ok=True)
        (hooks / 'post-checkout').write_bytes(b'#!/bin/sh\nexit 0\n')
        changed = protection.plan(self.root, via_global_dispatch=True)
        self.assertEqual(changed['conflicts'], [])
        self.assertNotEqual(changed['plan_hash'], proposal['plan_hash'])
        with self.assertRaises(RuntimeError):
            protection.apply(self.root, proposal['plan_hash'], via_global_dispatch=True)
        self.assertEqual(config.read_bytes(), original)
        self.assertFalse((self.root / '.git/hooks/pre-commit').exists())

    def test_global_dispatch_rejects_altered_path_spelling_and_repository_redirects(self):
        dispatcher = self.configure_global_dispatch()
        global_config = Path(os.environ['GIT_CONFIG_GLOBAL'])
        self.git('config', '--global', 'core.hooksPath', dispatcher.as_posix() + ' ')
        configured = global_config.read_bytes()
        proposal = protection.plan(self.root, via_global_dispatch=True)
        self.assertTrue(proposal['conflicts'])
        self.assertEqual(configured, global_config.read_bytes())
        with patch.dict(os.environ, {'GIT_DIR': str(self.root / '.git')}):
            with self.assertRaisesRegex(RuntimeError, 'Git directory overrides'):
                protection.plan(self.root, via_global_dispatch=True)

    def test_global_dispatch_scanner_startup_failure_leaves_hooks_inactive(self):
        self.configure_global_dispatch()
        config = self.root / '.git/config'
        original = config.read_bytes()
        proposal = protection.plan(self.root, via_global_dispatch=True)
        failed = scanner_result('error', self.scanner) | {'reason': 'Gitleaks could not start'}
        with (
            patch.object(protection, 'scanner_status', return_value=failed),
            patch.object(protection, 'download_scanner') as download,
        ):
            with self.assertRaisesRegex(RuntimeError, 'Gitleaks could not start'):
                protection.apply(self.root, proposal['plan_hash'], via_global_dispatch=True)
            download.assert_not_called()

        bundle = Path(proposal['trusted_bundle'])
        self.assertEqual(config.read_bytes(), original)
        self.assertFalse((bundle / 'global-dispatch-active').exists())
        self.assertFalse((self.root / '.git/hooks/pre-commit').exists())
        self.assertFalse((self.root / '.git/hooks/pre-push').exists())

    def commit_dummy_scanner_rule(self):
        (self.root / '.gitleaks.toml').write_text(
            "[[rules]]\nid = 'synthetic-test'\ndescription = 'not a real secret'\n"
            "regex = '''[P]ROTECTION_TEST_DUMMY'''\n")
        self.git('add', '.gitleaks.toml')
        self.git('commit', '-m', 'test config')

    def test_real_scanner_staged_dummy_and_push_history(self):
        binary = integration_scanner()
        self.assets_patch.stop()
        self.scanner_patch.stop()
        self.assertEqual(binary.name, self.scanner.name)
        os.environ['PATH'] = str(binary.parent) + os.pathsep + os.environ['PATH']
        found = shutil.which('gitleaks')
        assert found is not None
        self.assertEqual(Path(found).resolve(), binary.resolve())
        with patch.object(protection, 'download_scanner') as download:
            report = self.install()
        download.assert_not_called()
        self.assertEqual(report['local_configuration'], 'pass')
        self.assertEqual(report['scanner']['status'], 'ready')
        self.assertEqual(Path(report['scanner']['path']).resolve(), binary.resolve())
        self.assertFalse((self.bundle() / 'tools' / binary.name).exists())
        self.assert_real_scanner_git_hooks('Push destination main is blocked')

    def test_global_dispatch_real_scanner_staged_dummy_and_push_history(self):
        binary = integration_scanner()
        self.assets_patch.stop()
        self.scanner_patch.stop()
        os.environ['PATH'] = str(binary.parent) + os.pathsep + os.environ['PATH']
        self.configure_global_dispatch()
        config = self.root / '.git/config'
        global_config = Path(os.environ['GIT_CONFIG_GLOBAL'])
        original_config = config.read_bytes()
        original_global = global_config.read_bytes()
        self.assertTrue(protection.plan(self.root)['conflicts'])
        def cli(action, *options):
            result = subprocess.run(
                [sys.executable, '-I', '-B', str(SKILL / 'scripts/project_protection.py'),
                 action, str(self.root), '--via-global-dispatch', *options],
                capture_output=True, encoding='utf-8', timeout=90,
            )
            self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
            return json.loads(result.stdout)

        proposal = cli('plan')
        self.assertEqual(proposal['conflicts'], [])
        self.assertFalse(proposal['global_dispatch']['active'])
        report = cli('bootstrap', '--apply', proposal['plan_hash'])
        self.assertEqual(report['local_configuration'], 'pass')
        self.assertEqual(cli('doctor')['local_configuration'], 'pass')
        self.assertEqual(Path(report['scanner']['path']).resolve(), binary.resolve())

        marker = Path(proposal['trusted_bundle']) / 'global-dispatch-active'
        marker.unlink()
        self.assertEqual(cli('doctor')['local_configuration'], 'fail')
        self.git('commit', '--allow-empty', '-m', 'interrupted setup', expected=1,
                 expected_error='global dispatch is not active')
        retry = cli('plan')
        self.assertEqual(cli('bootstrap', '--apply', retry['plan_hash'])['local_configuration'], 'pass')
        self.assert_real_scanner_git_hooks('Git main push guard: updates to refs/heads/main are blocked')

        self.assertEqual(config.read_bytes(), original_config)
        self.assertEqual(global_config.read_bytes(), original_global)

    def assert_real_scanner_git_hooks(self, main_push_error):
        self.git(
            'commit', '--allow-empty', '-m', 'reject main commit',
            expected=1, expected_error='Ordinary commits on main are blocked',
        )
        self.git('switch', '-c', 'feature')
        self.commit_dummy_scanner_rule()
        self.commit()
        dummy = self.root / 'dummy'
        dummy.write_text('clean content')
        self.git('add', 'dummy')
        self.git('commit', '-m', 'clean baseline')
        remote = (Path(self.temp.name) / 'remote.git').as_posix()
        self.git('init', '--bare', '--template=', '-b', 'main', remote)
        self.git('push', remote, 'HEAD:refs/heads/feature')
        clean_head = self.git('rev-parse', 'HEAD')
        self.assertEqual(self.git('--git-dir', remote, 'rev-parse', 'refs/heads/feature'), clean_head)
        self.git(
            'push', remote, 'HEAD:refs/heads/main',
            expected=1, expected_error=main_push_error,
        )
        self.git('--git-dir', remote, 'show-ref', '--verify', '--quiet', 'refs/heads/main', expected=1)
        dummy.write_text('PROTECTION_TEST_' + 'DUMMY')
        self.git('commit', '--allow-empty', '-m', 'unstaged dummy allowed')
        self.git('add', 'dummy')
        dummy.write_text('clean content')
        scan_failure = 'Secret scan failed or found a secret'
        self.git('commit', '-m', 'reject staged dummy', expected=1, expected_error=scan_failure)
        self.git('-c', 'core.hooksPath=/dev/null', 'commit', '-m', 'dummy middle commit')
        self.git('add', 'dummy')
        self.git('commit', '-m', 'remove dummy from tip')
        self.git(
            'push', remote, 'HEAD:refs/heads/feature',
            expected=1, expected_error=scan_failure,
        )
        self.assertEqual(self.git('--git-dir', remote, 'rev-parse', 'refs/heads/feature'), clean_head)
        self.git(
            'push', remote, 'HEAD:refs/heads/new-feature',
            expected=1, expected_error=scan_failure,
        )
        self.git('--git-dir', remote, 'show-ref', '--verify', '--quiet', 'refs/heads/new-feature', expected=1)
        (self.root / '.gitleaks.toml').write_text('invalid TOML [')
        self.git(
            'commit', '--allow-empty', '-m', 'scanner error',
            expected=1, expected_error=scan_failure,
        )
        self.git(
            'push', remote, 'HEAD:refs/heads/feature',
            expected=1, expected_error=scan_failure,
        )

    @unittest.skipUnless(sys.platform == 'win32', 'Windows Gitleaks archive integration')
    def test_provisions_verified_scanner_without_ambient_scanner_and_retries_after_bad_archive(self):
        archive = integration_archive()
        self.assets_patch.stop()
        self.scanner_patch.stop()
        entries = [
            entry for entry in os.environ['PATH'].split(os.pathsep)
            if not (Path(entry) / self.scanner.name).is_file()
        ]
        with patch.dict(os.environ, {'PATH': os.pathsep.join(entries)}):
            self.assertIsNone(shutil.which('gitleaks'))
            self.git('init', '--template=', '-b', 'main')
            config = self.root / '.git/config'
            original_config = config.read_bytes()
            with patch.object(protection, 'urlopen', return_value=io.BytesIO(b'damaged archive')) as fetch:
                proposal = protection.plan(self.root)
                self.assertEqual(proposal['conflicts'], [])
                self.assertEqual(config.read_bytes(), original_config)
                fetch.assert_not_called()
                with self.assertRaisesRegex(RuntimeError, '(?i)checksum'):
                    protection.apply(self.root, proposal['plan_hash'])
                fetch.assert_called_once()

            bundle = Path(proposal['trusted_bundle'])
            binary = bundle / 'tools' / self.scanner.name
            self.assertEqual(config.read_bytes(), original_config)
            self.git('config', '--local', '--get', 'core.hooksPath', expected=1)
            self.assertFalse(config.with_name('config.lock').exists())
            self.assertFalse(binary.exists())

            with patch.object(protection, 'urlopen', side_effect=lambda *args, **kwargs: archive.open('rb')) as fetch:
                retry = protection.plan(self.root)
                report = protection.apply(self.root, retry['plan_hash'])
                fetch.assert_called_once()
            self.assertEqual(report['local_configuration'], 'pass')
            self.assertEqual(report['scanner']['status'], 'ready')
            self.assertEqual(Path(report['scanner']['path']).resolve(), binary.resolve())
            self.assertEqual(report['scanner']['version'], '8.30.1')
            self.assertTrue((binary.parent / 'LICENSE').is_file())
            self.assertIsNone(shutil.which('gitleaks'))
            self.git('switch', '-c', 'feature')
            self.commit_dummy_scanner_rule()
            oid = self.commit()
            remote = (Path(self.temp.name) / 'remote.git').as_posix()
            self.git('init', '--bare', '--template=', '-b', 'main', remote)
            self.git('push', remote, 'HEAD:refs/heads/feature')
            self.assertEqual(self.git('--git-dir', remote, 'rev-parse', 'refs/heads/feature'), oid)
            dummy = self.root / 'dummy'
            dummy.write_text('PROTECTION_TEST_' + 'DUMMY')
            self.git('add', 'dummy')
            self.git(
                'commit', '-m', 'reject dummy with provisioned scanner',
                expected=1, expected_error='Secret scan failed or found a secret',
            )
            self.assertEqual(self.git('rev-parse', 'HEAD'), oid)

            binary.parent.rename(Path(self.temp.name) / 'removed-tools')
            self.assertEqual(protection.doctor(self.root)['scanner']['status'], 'error')

    def test_scanner_startup_error_preserves_configuration_and_allows_retry(self):
        self.git('init', '--template=', '-b', 'main')
        config = self.root / '.git/config'
        original_config = config.read_bytes()
        proposal = protection.plan(self.root)
        scanner = scanner_result('error', self.scanner) | {'reason': 'Gitleaks could not start'}
        with patch.object(protection, 'scanner_status', return_value=scanner), \
                patch.object(protection, 'download_scanner') as download:
            with self.assertRaisesRegex(RuntimeError, 'Gitleaks could not start'):
                protection.apply(self.root, proposal['plan_hash'])
            download.assert_not_called()
        self.assertEqual(config.read_bytes(), original_config)
        self.git('config', '--local', '--get', 'core.hooksPath', expected=1)
        self.assertFalse(config.with_name('config.lock').exists())
        self.assertFalse(Path(proposal['trusted_bundle']).exists())
        report = protection.apply(self.root, proposal['plan_hash'])
        self.assertEqual(report['local_configuration'], 'pass')

    def test_remote_url_is_not_printed(self):
        self.install()
        self.git('remote', 'add', 'origin', 'https://dummy-user:synthetic-value@example.invalid/repo')
        report = json.dumps(protection.doctor(self.root))
        self.assertNotIn('synthetic-value', report)
        self.assertNotIn('dummy-user', report)

    def test_first_install_with_multiple_worktrees_stops(self):
        self.git('init', '-b', 'main')
        self.commit()
        linked = Path(self.temp.name) / 'linked'
        self.git('worktree', 'add', '-b', 'linked', str(linked))
        for root in (self.root, linked):
            proposal = protection.plan(root)
            self.assertEqual(len(proposal['detected']['worktrees']), 2)
            self.assertTrue(proposal['conflicts'])
            with self.assertRaises(RuntimeError):
                protection.apply(root, proposal['plan_hash'])
        result = subprocess.run(['git', '-C', str(self.root), 'config', '--get', 'core.hooksPath'])
        self.assertEqual(result.returncode, 1)

    def test_upstream_only_remote_is_unverified(self):
        self.install()
        self.git('remote', 'add', 'upstream', 'https://example.invalid/repo')
        self.assertEqual(protection.doctor(self.root)['remote_protection'], 'unverified')

    def test_external_config_symlink_is_rejected(self):
        self.git('init', '-b', 'main')
        config = self.root / '.git/config'
        external = Path(self.temp.name) / 'external-config'
        original = config.read_bytes()
        external.write_bytes(original)
        link = self.root / '.git/config-link'
        try:
            link.symlink_to(external)
        except OSError as error:
            if getattr(error, 'winerror', None) == 1314:
                self.assertEqual(config.read_bytes(), original)
                self.fail('UNVERIFIED real Windows symlink: WinError 1314; privilege unavailable. '
                          'Original config preserved; mock coverage is a separate test, not a pass for this case.')
            raise
        config.unlink()
        link.rename(config)
        proposal = protection.plan(self.root)
        self.assertTrue(proposal['conflicts'])
        with self.assertRaises(RuntimeError):
            protection.apply(self.root, proposal['plan_hash'])
        self.assertEqual(external.read_bytes(), original)
        self.assertTrue(config.is_symlink())

    def test_worktree_config_symlink_cannot_enable_future_branch_hooks(self):
        self.git('init', '-b', 'main')
        self.git('config', 'extensions.worktreeConfig', 'true')
        tracked_config = self.root / 'branch-config'
        tracked_config.write_text('[user]\n name = Test\n')
        (self.root / '.git/config.worktree').symlink_to(tracked_config)
        proposal = protection.plan(self.root)
        self.assertIn('config.worktree', ' '.join(proposal['detected']['config_symlinks']))
        self.assertTrue(proposal['conflicts'])
        with self.assertRaises(RuntimeError):
            protection.apply(self.root, proposal['plan_hash'])
        self.assertEqual(tracked_config.read_text(), '[user]\n name = Test\n')
        self.assertFalse(self.bundle().exists())
        (self.root / '.git/config.worktree').unlink()
        self.install()
        self.git('switch', '-c', 'feature')
        self.commit()
        linked = Path(self.temp.name) / 'linked'
        self.git('worktree', 'add', '-b', 'linked', str(linked))
        linked_config = Path(protection.git(linked, 'rev-parse', '--absolute-git-dir')) / 'config.worktree'
        tracked_config = linked / 'branch-config'
        tracked_config.write_text('[user]\n name = Test\n')
        linked_config.symlink_to(tracked_config)
        report = protection.doctor(linked)
        self.assertEqual(report['local_configuration'], 'fail')
        self.assertIn(str(linked_config), report['applicability']['config_symlinks'])
        self.assertEqual(protection.doctor(self.root)['local_configuration'], 'pass')

    def test_concurrent_config_before_activation_is_preserved(self):
        self.git('init', '-b', 'main')
        proposal = protection.plan(self.root)
        original_open = Path.open
        root = self.root

        def interleaved_open(path, *args, **kwargs):
            if path.name == 'manifest.json' and args == ('xb',):
                subprocess.run(['git', '-C', str(root), 'config', '--local',
                                'core.hooksPath', '/concurrent-hooks'], check=True)
            return original_open(path, *args, **kwargs)

        with patch.object(Path, 'open', interleaved_open):
            with self.assertRaises(RuntimeError):
                protection.apply(self.root, proposal['plan_hash'])
        self.assertEqual(self.git('config', '--get', 'core.hooksPath'), '/concurrent-hooks')
        self.assertFalse((self.root / '.git/config.lock').exists())

    def test_existing_git_config_lock_is_preserved(self):
        self.git('init', '-b', 'main')
        proposal = protection.plan(self.root)
        lock = self.root / '.git/config.lock'
        lock.write_text('another writer')
        original = (self.root / '.git/config').read_bytes()
        with self.assertRaises(FileExistsError):
            protection.apply(self.root, proposal['plan_hash'])
        self.assertEqual(lock.read_text(), 'another writer')
        self.assertEqual((self.root / '.git/config').read_bytes(), original)

    def test_next_git_writer_lock_is_preserved_after_activation(self):
        self.git('init', '-b', 'main')
        proposal = protection.plan(self.root)
        original_replace = os.replace
        lock = self.root / '.git/config.lock'

        def interleaved_replace(source, destination):
            original_replace(source, destination)
            lock.write_text('next writer owns this lock')

        with patch.object(protection.os, 'replace', interleaved_replace):
            protection.apply(self.root, proposal['plan_hash'])
        self.assertEqual(lock.read_text(), 'next writer owns this lock')
        self.assertEqual(self.git('config', '--get', 'core.hooksPath'), (self.bundle() / 'hooks').as_posix())

    def test_hanging_scanner_times_out_and_normal_retry_succeeds(self):
        self.install()
        self.git('switch', '-c', 'feature')
        oid = self.commit()
        ready = self.bin / 'child-port'
        child = (
            'import socket, time\nfrom pathlib import Path\n'
            'with socket.socket() as server:\n'
            '    server.bind(("127.0.0.1", 0))\n    server.listen()\n'
            f'    Path({str(ready)!r}).write_text(str(server.getsockname()[1]))\n'
            '    time.sleep(20)\n'
        )
        self.write_scanner(
            'import subprocess, sys, time\n'
            'print("SYNTHETIC_PRIVATE_OUTPUT", flush=True)\n'
            'print("SYNTHETIC_PRIVATE_ERROR", file=sys.stderr, flush=True)\n'
            f'subprocess.Popen([sys.executable, "-I", "-c", {child!r}])\n'
            'time.sleep(30)\n')
        commit = ['git', '-C', str(self.root), 'commit', '--allow-empty', '-m', 'scan retry']
        push = ['sh', (self.bundle() / 'hooks/pre-push').as_posix()]
        rows = f"HEAD {oid} refs/heads/feature {'0' * 40}\n"
        with patch.dict(os.environ, {'PROJECT_PROTECTION_SCAN_TIMEOUT': '3'}):
            for command, stdin in ((commit, None), (push, rows)):
                result = subprocess.run(command, cwd=self.root, input=stdin, text=True,
                                        capture_output=True, timeout=8)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn('timed out after 3s', result.stderr)
                self.assertIn('scan incomplete', result.stderr)
                self.assertIn('PROJECT_PROTECTION_SCAN_TIMEOUT=300', result.stderr)
                self.assertNotIn('SYNTHETIC_PRIVATE', result.stdout + result.stderr)
                port = int(ready.read_text())
                ready.unlink()
                with socket.socket() as client:
                    client.settimeout(2)
                    self.assertNotEqual(client.connect_ex(('127.0.0.1', port)), 0)
            self.write_scanner('import sys\nsys.exit(0)\n')
            # A successful retry is allowed; timeout does not leave a permanent block.
            self.git('commit', '--allow-empty', '-m', 'successful retry')
            self.hook(rows)

    def test_scan_timeout_default_bounds_and_invalid_values(self):
        guard_spec = importlib.util.spec_from_file_location('protection_guard', SKILL / 'assets/guard.py')
        assert guard_spec and guard_spec.loader
        guard = importlib.util.module_from_spec(guard_spec)
        guard_spec.loader.exec_module(guard)
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(guard.scan_timeout(), 60)
        for raw in ('0', '-1', '601', 'infinite', '0.5', ''):
            with self.subTest(raw=raw), patch.dict(os.environ, {'PROJECT_PROTECTION_SCAN_TIMEOUT': raw}):
                with self.assertRaises(RuntimeError) as error:
                    guard.scan_timeout()
                if raw == 'infinite':
                    self.assertNotIn(raw, str(error.exception))
        with patch.dict(os.environ, {'PROJECT_PROTECTION_SCAN_TIMEOUT': '600'}):
            self.assertEqual(guard.scan_timeout(), 600)

    def test_noncanonical_root_is_normalized_without_allowing_nested_targets(self):
        self.git('init', '-b', 'main')
        holder = self.root.parent / 'holder'
        holder.mkdir()
        alias = holder / '..' / self.root.name
        canonical = self.root.resolve()
        self.assertEqual(protection.plan(alias), protection.plan(canonical))
        proposal = protection.plan(alias)
        self.assertEqual(protection.apply(alias, proposal['plan_hash'])['local_configuration'], 'pass')
        self.assertEqual(protection.doctor(alias)['target'], str(canonical))
        nested = self.root / 'nested'
        nested.mkdir()
        with self.assertRaisesRegex(RuntimeError, 'repository root'):
            protection.plan(nested)

    def test_windows_termination_keeps_timeout_failure_and_uses_fallback(self):
        guard_spec = importlib.util.spec_from_file_location('guard_windows_test', SKILL / 'assets/guard.py')
        assert guard_spec and guard_spec.loader
        guard = importlib.util.module_from_spec(guard_spec)
        guard_spec.loader.exec_module(guard)
        process = Mock()
        process.pid = 12345
        process.poll.return_value = None
        with patch.object(guard.sys, 'platform', 'win32'), patch.object(guard.subprocess, 'run') as run, \
                patch.object(guard, 'trusted_executable', return_value='C:/Windows/System32/taskkill.exe'):
            run.side_effect = subprocess.TimeoutExpired('taskkill', 10)
            guard.stop_scanner(process)
        process.kill.assert_called_once()
        process.wait.assert_called_once_with(timeout=10)
        self.assertEqual(run.call_args.args[0], ['C:/Windows/System32/taskkill.exe', '/PID', '12345', '/T', '/F'])
        self.assertEqual(run.call_args.kwargs['stdout'], subprocess.DEVNULL)
        self.assertEqual(run.call_args.kwargs['stderr'], subprocess.DEVNULL)

    def test_missing_scanner_isolated_even_with_ambient_scanner_on_path(self):
        self.install()
        self.git('switch', '-c', 'feature')
        self.git_oid = self.commit()
        ambient = Path(self.temp.name) / 'ambient-tools'
        ambient.mkdir()
        candidate = ambient / self.scanner.name
        candidate.touch()  # Lookup only.
        candidate.chmod(0o755)
        with patch.dict(os.environ, {'PATH': str(ambient) + os.pathsep + os.environ['PATH']}):
            found = shutil.which('gitleaks')
            assert found is not None
            self.assertEqual(Path(found).resolve(), candidate.resolve())
            self.assert_missing_scanner()
        self.assertTrue(candidate.exists())

    def test_config_symlink_detection_mock_without_creation_privilege(self):
        self.git('init', '-b', 'main')
        config = (self.root / '.git/config').resolve()
        original = config.read_bytes()
        real_is_symlink = Path.is_symlink
        with patch.object(Path, 'is_symlink', lambda path: path == config or real_is_symlink(path)):
            proposal = protection.plan(self.root)
            self.assertTrue(any('symlink' in conflict for conflict in proposal['conflicts']))
            with self.assertRaises(RuntimeError):
                protection.apply(self.root, proposal['plan_hash'])
        self.assertEqual(config.read_bytes(), original)
        self.assertFalse(config.is_symlink())

    def test_real_symlink_privilege_failure_is_not_reported_as_pass(self):
        denied = FixtureWindowsError(1314, 'synthetic privilege failure')
        with patch.object(Path, 'symlink_to', side_effect=denied):
            with self.assertRaisesRegex(AssertionError, 'UNVERIFIED real Windows symlink.*1314'):
                self.test_external_config_symlink_is_rejected()
        self.assertTrue((self.root / '.git/config').is_file())
        self.assertFalse((self.root / '.git/config').is_symlink())

    def test_python_does_not_receive_rust_ci(self):
        (self.root / 'pyproject.toml').write_text('[project]\nname="dummy"\n')
        report = self.install()
        self.assertEqual(report['applicability']['technologies'], ['python'])
        self.assertFalse((self.root / '.github').exists())


if __name__ == '__main__':
    unittest.main()
