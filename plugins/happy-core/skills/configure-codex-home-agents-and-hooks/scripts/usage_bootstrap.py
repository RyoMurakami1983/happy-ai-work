"""Plan an optional, local Codex usage installation. Never import a supplied bundle."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUNDLE = "396985eb518cb0e3b45f78960c7de88c9517d831bd388aa524846939d5e77435"
EVENTS = {"SessionStart": 15, "SessionEnd": 3}
Plan = list[tuple[str, str | None, str]]


def read(path: Path) -> str | None:
    for part in (path, *path.parents):
        if part.is_symlink() or getattr(part, "is_junction", lambda: False)():
            raise ValueError(f"Refusing linked path: {part}")
    return path.read_bytes().decode() if path.exists() else None


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return obj


def parse(text):
    data = json.loads(text, object_pairs_hook=unique)
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object")
    return data


def render(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2) + "\n"


def relative(parent, name):
    if not isinstance(name, str) or not name or Path(name).anchor or ".." in Path(name).parts:
        raise ValueError("Expected a relative project path")
    folder = (parent / name).resolve(strict=True)
    if not folder.is_dir() or not folder.is_relative_to(parent):
        raise ValueError("Project is outside the selected development directory")
    return folder


def identity(checkout):
    # Only inspect the local origin. Never run project code or resolve a remote.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    if not (checkout / ".git").exists():
        raise ValueError(f"Missing Git checkout: {checkout}")
    result = subprocess.run(["git", "-C", str(checkout), "config", "--local", "--no-includes",
                             "--get-all", "remote.origin.url"], env=env, capture_output=True,
                            text=True, timeout=20, check=False)
    match = re.fullmatch(r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
                         r"([\w.-]+/[\w.-]+?)(?:\.git)?/?", result.stdout.strip(), re.ASCII | re.I)
    if result.returncode or not match:
        raise ValueError(f"Expected one GitHub origin: {checkout}")
    remote = "github.com/" + match[1].lower()
    slug = re.sub("[^a-z0-9]+", "-", remote.split("/")[-1]).strip("-")[:40] or "repo"
    key = slug + "-" + hashlib.sha1(remote.encode(), usedforsecurity=False).hexdigest()[:10]
    return key, remote


def learning_roots(profile, base):
    entries = []
    for row in profile:
        if not isinstance(row, dict) or set(row) - {"path", "key", "checkout"}:
            raise ValueError("Invalid project definition")
        folder = relative(base, row.get("path"))
        checkout = relative(folder, row.get("checkout", "."))
        if folder == base or any(folder.is_relative_to(e["path"]) or
                                 Path(e["path"]).is_relative_to(folder) for e in entries):
            raise ValueError("Overlapping project roots")
        key, remote = identity(checkout)
        if row.get("key") != key:
            raise ValueError(f"Repository mismatch: {folder}")
        if any(e["key"] == key for e in entries):
            raise ValueError("Duplicate project identity")
        for root in {folder, checkout}:
            for name in ("config.toml", "hooks.json"):
                text = read(root / ".codex" / name) or ""
                if re.search("te_bootstrap|tokeneconomizer|codex_common_hook", text, re.I):
                    raise ValueError(f"Review existing project hook: {root}")
        entry = dict(path=str(folder), key=key)
        if checkout != folder:
            if (folder / ".git").exists():
                raise ValueError("Umbrella must not be another checkout")
            entry["umbrella"] = remote
        entries.append(entry)
    return entries


def bundle_files(folder, *, verify_only=False):
    files = {}
    for top in ("scripts", "lib"):
        for path in (folder / top).rglob("*"):
            if path.is_file() and (top == "scripts" or path.suffix in (".py", ".json")):
                content = read(path)
                if content is None:
                    raise ValueError(f"Distribution file disappeared: {path}")
                files[path.relative_to(folder).as_posix()] = content
    digest = {k: hashlib.sha256(v.encode()).hexdigest() for k, v in files.items()}
    if hashlib.sha256(json.dumps(digest, sort_keys=True).encode()).hexdigest() != BUNDLE:
        raise ValueError("Expected the verified TokenEconomizer 7cdeb26 distribution")
    if verify_only:
        return files
    license_text = read(folder / "LICENSE")
    if not license_text:
        raise ValueError("Distribution requires LICENSE")
    files["LICENSE"] = license_text
    return files


def add(plan, path, new):
    old = read(path)
    if old is not None and old.replace("\r\n", "\n") != new.replace("\r\n", "\n"):
        raise ValueError(f"Preserving a different existing runtime file: {path}")
    plan.append((str(path), old, new if old is None else old))


def merge_hooks(original, command):
    doc = parse(original if original is not None else '{"hooks":{}}')
    hooks = doc.setdefault("hooks", {})
    if not isinstance(hooks, dict):
        raise ValueError("Invalid hooks.json")
    found = set()
    for event, groups in hooks.items():
        if not isinstance(groups, list):
            raise ValueError("Invalid hook groups")
        for group in groups:
            if not isinstance(group, dict) or not isinstance(group.get("hooks"), list):
                raise ValueError("Invalid hook group")
            for handler in group["hooks"]:
                if not isinstance(handler, dict):
                    raise ValueError("Invalid hook handler")
                if not re.search("codex_common_hook|te_bootstrap|tokeneconomizer",
                                 json.dumps(handler), re.I):
                    continue
                expected = dict(type="command", command=command, commandWindows=command,
                                timeout=EVENTS.get(event))
                if (event not in EVENTS or event in found or handler != expected
                        or group != {"hooks": [handler]}):
                    raise ValueError("Existing or duplicate TokenEconomizer hook; review before migration")
                found.add(event)
    for event, timeout in EVENTS.items():
        if event not in found:
            hooks.setdefault(event, []).append(dict(hooks=[dict(
                type="command", command=command, commandWindows=command, timeout=timeout)]))
    return original if len(found) == 2 else render(doc)


def usage_plan(home, profile, base, bundle, existing):
    doc = parse(profile.read_text(encoding="utf-8-sig"))
    if set(doc) != {"version", "projects"} or doc["version"] != 1 or not isinstance(doc["projects"], list):
        raise ValueError("Expected version 1 with a projects list")
    runtime = existing.resolve(strict=True) if existing else home / "happy-ai-work" / "usage"
    plan: Plan = []
    add(plan, runtime / "codex_usage.py", (HERE / "codex_usage.py").read_text(encoding="utf8"))
    print(f"history: {runtime / 'codex_usage.py'} --history-only")
    if not doc["projects"]:
        if existing and any(a != b for _, a, b in plan):
            raise ValueError("Existing runtime is incomplete")
        return plan
    if not base or not bundle:
        raise ValueError("Learning requires --dev-root and --te-bundle")
    entries = learning_roots(doc["projects"], base.resolve(strict=True))
    config = read(home / "config.toml")
    cfg = tomllib.loads(config or "")
    if set(cfg.get("hooks", {})) - {"state"} or any(
        "tokeneconomizer" in name.lower() and item.get("enabled", True)
        for name, item in cfg.get("plugins", {}).items()
    ):
        raise ValueError("Review existing inline or plugin hooks")
    if config is not None:
        plan.append((str(home / "config.toml"), config, config))
    # Adoption only verifies the existing installation. It never upgrades in place.
    source = bundle.resolve(strict=True)
    target = source if existing else runtime / "tokeneconomizer"
    files = bundle_files(source, verify_only=bool(existing))
    for name, content in sorted(files.items()):
        add(plan, target / name, content)
    boot = target / "scripts/te_bootstrap.py"
    policy = runtime / "learning.json"
    bridge = runtime / "codex_common_hook.py"
    add(plan, bridge, (HERE / bridge.name).read_text(encoding="utf8"))
    add(plan, policy, render(dict(include=[e["path"] for e in entries], exclude=[],
                                  learning_roots=entries, bootstrap=str(boot),
                                  bootstrap_sha256=hashlib.sha256(files["scripts/te_bootstrap.py"].encode()).hexdigest())))
    argv = [sys.executable, "-I", "-B", "-X", "utf8", str(bridge), str(policy)]
    if any(re.search(r'[%!&|<>^"\r\n]', arg) for arg in argv):
        raise ValueError("Unsafe command path")
    command = subprocess.list2cmdline(argv)
    hooks = home / "hooks.json"
    old = read(hooks)
    plan.append((str(hooks), old, merge_hooks(old, command)))
    if existing and any(a != b for _, a, b in plan):
        raise ValueError("Existing runtime is incomplete")
    print("learning:", ", ".join(e["path"] for e in entries))
    print("SessionStart (15s), SessionEnd (3s):", command)
    print("Review Trust locally. No trust decisions are copied or written.")
    return plan
