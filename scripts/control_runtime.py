#!/usr/bin/env python3
"""Call the explicitly attached local control channel; never collects chats."""
import argparse
import json
import subprocess
import sys
from pathlib import Path


def resolve_local(workspace, relative, *, file=False):
    relative = Path(relative)
    target = workspace / relative
    if relative.is_absolute() or ".." in relative.parts or target.resolve() != target.absolute() or not target.resolve().is_relative_to(workspace):
        raise ValueError("Runtime attachment must stay inside the bound workspace")
    if file and not target.is_file():
        raise ValueError("Attached runtime file is unavailable")
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("action", choices=["status", "off", "on", "exclude", "include", "select"])
    parser.add_argument('--selection-file',type=Path)
    parser.add_argument("--scope", choices=["project", "global"], default="project")
    parser.add_argument("--kind", choices=["thread", "item", "fragment"])
    parser.add_argument("--revision")
    parser.add_argument("--start", type=int)
    parser.add_argument("--end", type=int)
    parser.add_argument("--target")
    args = parser.parse_args()
    try:
        root = args.workspace.resolve()
        binding = json.loads((root / "project-learning/project-binding.json").read_text(encoding="utf-8-sig"))
        manifest_path = resolve_local(root, "project-learning/runtime-attachment.json", file=True)
        manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
        if manifest.get("schema_version") != "project-learning/runtime-attachment/1" or manifest.get("codex_project_id") != binding["codex_project_id"] or Path(binding["workspace_root"]).resolve() != root:
            raise ValueError("Runtime attachment and bound host identity do not match")
        backend = resolve_local(root, manifest["backend_root"])
        resolve_local(root, str((backend / "ambient/control.py").relative_to(root)), file=True)
        database = resolve_local(root, manifest["database"], file=True)
        if args.action in {"exclude", "include"} and (not args.kind or not args.target or args.scope != "project"):
            raise ValueError("Exact local thread/item identity required")
        command = [sys.executable, "-X", "utf8", "-m", "ambient.control", "--database", str(database),
            "--workspace", str(root), "--channel", "conversation", args.action]
        if args.scope == "global": command.extend(["--scope", "*"])
        if args.kind: command.extend(["--kind", args.kind])
        if args.target: command.extend(["--target", args.target])
        if args.selection_file is not None:command.extend(['--selection-file',str(args.selection_file.resolve())])
        if args.revision is not None: command.extend(['--revision',args.revision])
        if args.start is not None: command.extend(['--start',str(args.start)])
        if args.end is not None: command.extend(['--end',str(args.end)])
        completed = subprocess.run(command, cwd=backend, capture_output=True, text=True, encoding="utf-8", timeout=30,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0)
        receipt = json.loads(completed.stdout)
        if completed.returncode or receipt.get("status") not in {"persisted", "read"}:
            print(json.dumps({"status":"not_confirmed", "control_receipt":receipt},ensure_ascii=False)); return 1
        print(json.dumps(receipt,ensure_ascii=False)); return 0
    except (ValueError, KeyError, TypeError, OSError, subprocess.TimeoutExpired) as error:
        print(json.dumps({"status":"not_confirmed", "reason":str(error)},ensure_ascii=False)); return 1


if __name__ == "__main__": raise SystemExit(main())
