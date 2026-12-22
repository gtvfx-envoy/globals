"""Launch VS Code with an Envoy Stack generated from local bundles.

The wrapper discovers bundles under ``ENVOY_BNDL_ROOTS`` and writes a local
``.estack`` file. VS Code inherits ``ENVOY_STACK`` so Envoy commands in its
terminals use the same ordered bundle collection without repeating discovery.

The cached Stack is regenerated when ``ENVOY_BNDL_ROOTS`` changes or when the
bundle-root directory layout changes.

"""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path

import envoy

log = logging.getLogger(__name__)


def _localDataRoot() -> Path:
    """Return the platform-appropriate root for generated application data."""
    if os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            return Path(local_app_data).expanduser()
        return Path.home() / "AppData" / "Local"

    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches"

    xdg_cache_home = os.environ.get("XDG_CACHE_HOME")
    if xdg_cache_home:
        return Path(xdg_cache_home).expanduser()
    return Path.home() / ".cache"


_CONFIG_DIR = _localDataRoot() / "gt" / "envoy"

#: Path where the generated local Stack is written.
LOCAL_STACK_PATH: Path = _CONFIG_DIR / "local.estack"

#: Sidecar metadata used for staleness detection.
_META_PATH: Path = _CONFIG_DIR / "local_stack_meta.json"


def _splitBundleRoots(roots_value: str) -> list[str]:
    """Split an ``ENVOY_BNDL_ROOTS`` value for the current platform."""
    separator = ";" if os.name == "nt" else ":"
    return [root.strip() for root in roots_value.split(separator) if root.strip()]


def _scanMtimes(roots: list[str]) -> dict[str, float]:
    """Return modification times for each root and its immediate children.

    Two levels detect new or removed clones and changes to bundle marker
    directories without recursively scanning every repository.

    Args:
        roots: Bundle discovery roots to inspect.

    Returns:
        A mapping of directory paths to modification times.

    """
    mtimes: dict[str, float] = {}
    for root_value in roots:
        root = Path(root_value)
        if not root.is_dir():
            continue
        try:
            mtimes[str(root)] = root.stat().st_mtime
            for child in root.iterdir():
                if child.is_dir():
                    mtimes[str(child)] = child.stat().st_mtime
        except OSError as exc:
            log.debug("Could not stat %s: %s", root_value, exc)
    return mtimes


def _isStackStale(roots_value: str) -> bool:
    """Return whether the generated local Stack should be regenerated."""
    if not LOCAL_STACK_PATH.exists() or not _META_PATH.exists():
        return True

    try:
        metadata = json.loads(_META_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return True

    if not isinstance(metadata, dict):
        return True

    if metadata.get("bndl_roots") != roots_value:
        log.debug("ENVOY_BNDL_ROOTS changed; regenerating %s", LOCAL_STACK_PATH)
        return True

    roots = _splitBundleRoots(roots_value)
    if _scanMtimes(roots) != metadata.get("depth2_mtimes", {}):
        log.debug("Bundle root layout changed; regenerating %s", LOCAL_STACK_PATH)
        return True

    try:
        envoy.Stack(LOCAL_STACK_PATH)
    except (OSError, envoy.EnvoyError):
        log.debug("Cached Stack is invalid; regenerating %s", LOCAL_STACK_PATH)
        return True

    return False


def _stackDocument(bundle_paths: list[str]) -> dict[str, object]:
    """Build the strict Stack document written by this wrapper.

    Args:
        bundle_paths: Ordered, absolute bundle paths from Envoy discovery.

    Returns:
        A JSON-serializable Envoy Stack document.

    """
    return {
        # The stack name comes from the ``local.estack`` file name, not a
        # document field — the Envoy Stack schema rejects unknown fields.
        "namespace": "gt:local",
        "source": {"type": "local"},
        "metadata": {"generated_by": "gtvfx.vscode.wrapper"},
        "bundles": [{"path": bundle_path} for bundle_path in bundle_paths],
    }


def writeLocalStack(*, force: bool = False) -> Path:
    """Discover Envoy bundles and write a validated local Stack.

    Args:
        force: Bypass staleness detection and always regenerate.

    Returns:
        The path to the written or unchanged ``local.estack`` file.

    Raises:
        RuntimeError: No bundles are found under ``ENVOY_BNDL_ROOTS``.
        envoy.EnvoyError: The generated Stack fails Envoy validation.

    """
    roots_value = os.environ.get("ENVOY_BNDL_ROOTS", "")
    if not force and not _isStackStale(roots_value):
        log.debug("Local Stack is up to date: %s", LOCAL_STACK_PATH)
        return LOCAL_STACK_PATH

    log.debug("Scanning for Envoy bundles under ENVOY_BNDL_ROOTS")
    bundles = envoy.discoverBundlesAuto()
    bundle_paths = [str(bundle.root) for bundle in bundles]
    if not bundle_paths:
        raise RuntimeError(
            "No Envoy bundles were discovered. Set ENVOY_BNDL_ROOTS to one "
            "or more directories containing bundles."
        )

    _CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    LOCAL_STACK_PATH.write_text(
        json.dumps(_stackDocument(bundle_paths), indent=2) + "\n",
        encoding="utf-8",
    )

    # Validate against the installed Envoy version before launching VS Code.
    envoy.Stack(LOCAL_STACK_PATH)
    log.info("Wrote %d bundle(s) to %s", len(bundle_paths), LOCAL_STACK_PATH)

    roots = _splitBundleRoots(roots_value)
    _META_PATH.write_text(
        json.dumps(
            {
                "bndl_roots": roots_value,
                "depth2_mtimes": _scanMtimes(roots),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return LOCAL_STACK_PATH


def _fallbackCodePaths() -> tuple[Path, ...]:
    """Return conventional VS Code executable paths for this platform."""
    if os.name == "nt":
        local_app_data = _localDataRoot()
        program_files = Path(os.environ.get("ProgramFiles", "C:/Program Files"))
        return (
            local_app_data / "Programs" / "Microsoft VS Code" / "bin" / "code.cmd",
            local_app_data / "Programs" / "Microsoft VS Code" / "Code.exe",
            program_files / "Microsoft VS Code" / "bin" / "code.cmd",
            program_files / "Microsoft VS Code" / "Code.exe",
        )

    if sys.platform == "darwin":
        return (
            Path("/Applications/Visual Studio Code.app/Contents/MacOS/Electron"),
            Path.home()
            / "Applications"
            / "Visual Studio Code.app"
            / "Contents"
            / "MacOS"
            / "Electron",
        )

    return (Path("/usr/bin/code"), Path("/usr/local/bin/code"), Path("/snap/bin/code"))


def resolveCodeExecutable() -> str:
    """Return the VS Code executable path.

    Resolution checks ``VSCODE_EXE``, the ``code`` and ``code-insiders`` PATH
    commands, then conventional Windows, macOS, or Linux install locations.

    Returns:
        The resolved executable path or command.

    Raises:
        FileNotFoundError: VS Code cannot be located.

    """
    explicit = os.environ.get("VSCODE_EXE", "").strip()
    if explicit and Path(explicit).expanduser().exists():
        return str(Path(explicit).expanduser())

    for command in ("code", "code-insiders"):
        executable = shutil.which(command)
        if executable:
            return executable

    fallback_paths = _fallbackCodePaths()
    for candidate in fallback_paths:
        if candidate.exists():
            return str(candidate)

    paths_tried = ", ".join(str(path) for path in fallback_paths)
    raise FileNotFoundError(
        "Cannot locate the VS Code executable. "
        f"Tried PATH and fallback locations ({paths_tried}). "
        "Set VSCODE_EXE to override."
    )


def launch(extra_args: list[str]) -> subprocess.Popen:
    """Generate a local Stack when stale and spawn VS Code.

    VS Code receives ``ENVOY_STACK`` in a child-only environment. Obsolete
    wrapper variables are removed so they cannot override or confuse the
    current Stack selection.

    Args:
        extra_args: Arguments forwarded verbatim to the VS Code executable.

    Returns:
        The running process.

    Raises:
        FileNotFoundError: VS Code cannot be located.
        RuntimeError: No Envoy bundles are discovered.
        envoy.EnvoyError: The generated Stack fails Envoy validation.

    """
    stack_path = writeLocalStack()
    code_executable = resolveCodeExecutable()

    child_environment = os.environ.copy()
    child_environment.pop("ENVOY_BUNDLES_CONFIG", None)
    child_environment.pop("ENVOY_LOCAL_STACK", None)
    child_environment["ENVOY_STACK"] = str(stack_path)

    log.debug("Spawning VS Code: %s %s", code_executable, extra_args)
    return subprocess.Popen(
        [code_executable, *extra_args],
        env=child_environment,
    )
