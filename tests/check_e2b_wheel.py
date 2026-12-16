"""Optional offline check of the smoke mock against the exact PyPI wheel on stdin."""

import ast
import sys
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

DIGEST = "2317ea809ebc2a95a18f0a4e2123b3efc1eacf5d74f119916f2476e450e8dc37"


def members(tree, name):
    cls, = (c for c in tree.body if isinstance(c, ast.ClassDef) and c.name == name)
    return {f.name: f for f in cls.body if isinstance(f, ast.FunctionDef)}


def fields(tree, name):
    cls, = (c for c in tree.body if isinstance(c, ast.ClassDef) and c.name == name)
    return {f.target.id for f in cls.body if isinstance(f, ast.AnnAssign)}


def check(payload):
    if sha256(payload).hexdigest() != DIGEST:
        raise ValueError("expected the reviewed e2b 2.68.0 wheel")
    # Inspect declarations only. No imports, extraction, installation or calls to SDK code.
    mock = ast.parse(Path(__file__).with_name("test_e2b_smoke.py").read_bytes())
    with ZipFile(BytesIO(payload)) as archive:
        def module(path):
            return ast.parse(archive.read("e2b/" + path + ".py"))

        options = fields(module("connection_config"), "ApiParams")
        methods = (
            ("SDK", "E2B", "client", "E2B", "__init__"),
            ("SDK", "template_info", "template_sync/main", "Template", "get_info"),
            ("SDK", "create", "sandbox_sync/main", "Sandbox", "create"),
            ("SDK", "get_info", "sandbox_sync/sandbox_api", "SandboxApi", "_cls_get_info"),
            ("Box", "get_info", "sandbox_sync/main", "Sandbox", "get_info"),
            ("Box", "kill", "sandbox_sync/main", "Sandbox", "kill"),
            ("Box", "run", "sandbox_sync/commands/command", "Commands", "run"),
            ("Box", "__iter__", "sandbox_sync/commands/command_handle", "CommandHandle", "__iter__"),
            ("Box", "wait", "sandbox_sync/commands/command_handle", "CommandHandle", "wait"),
        )
        for double, method, path, cls, name in methods:
            actual = members(module(path), cls)[name].args
            used = members(mock, double)[method].args
            positional = [a.arg for a in actual.args[1:]]
            required = set(positional[:len(positional) - len(actual.defaults)])
            required.update(a.arg for a, default in zip(actual.kwonlyargs, actual.kw_defaults)
                            if default is None)
            permitted = set(positional) | {a.arg for a in actual.kwonlyargs}
            if actual.kwarg and ast.unparse(actual.kwarg.annotation) in (
                    "Unpack[ApiParams]", "Unpack[E2BClientParams]"):
                permitted.update(options)
            args = [a.arg for a in used.args[1:]]
            provided = set(args) | {a.arg for a in used.kwonlyargs}
            if args != positional[:len(args)] or not required <= provided <= permitted:
                raise ValueError(f"signature mismatch for {cls}.{name}")

        for path, cls, names in (
            ("template/types", "TemplateDetail", "template_id names public is_default build_status default_build"),
            ("template/types", "TemplateBuildInfo", "status build_id cpu_count memory_mb envd_version"),
            ("sandbox/sandbox_api", "SandboxInfo", "sandbox_id template_id sandbox_domain state "
             "started_at end_at cpu_count memory_mb envd_version volume_mounts network "
             "allow_internet_access lifecycle"),
            ("sandbox/commands/command_handle", "CommandResult", "exit_code error stdout stderr"),
        ):
            if not set(names.split()) <= fields(module(path), cls):
                raise ValueError(f"field mismatch for {cls}")
    print("e2b 2.68.0 wheel SHA-256, 9 call signatures and 4 result shapes verified")


if __name__ == "__main__":
    check(sys.stdin.buffer.read(500_001))
