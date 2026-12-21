"""Entry point for gtvfx.vscode.wrapper.

Invoked as the alias for the ``vscode`` envoy command::

    # envoy_env/commands.json
    "vscode": {
        "alias": ["python", "-m", "gtvfx.vscode.wrapper"],
        "environment": ["python_env.json", "vscode_env.json"]
    }

Generates or reuses a cached ``local.estack`` from bundles discovered under
``ENVOY_BNDL_ROOTS``, then launches VS Code with ``ENVOY_STACK`` set so Envoy
commands in VS Code terminals resolve bundles from the generated Stack.

Any arguments passed on the command line are forwarded verbatim to ``code``::

    envoy vscode                               # open VS Code
    envoy vscode path/to/workspace.code-workspace
    envoy vscode --new-window
    envoy vscode --wait file.py

"""

from __future__ import annotations

import logging
import sys

import envoy

from . import _wrapper as wrapper

logging.basicConfig(
    level=logging.WARNING,
    format='%(levelname)s %(name)s: %(message)s',
)
log = logging.getLogger(__name__)


def main() -> None:
    """Discover bundles, write the local Stack, and spawn VS Code."""
    extra_args = sys.argv[1:]

    try:
        proc = wrapper.launch(extra_args)
    except (FileNotFoundError, RuntimeError, envoy.EnvoyError) as exc:
        log.error("%s", exc)
        sys.exit(1)

    proc.wait()

    if proc.returncode:
        log.error("VS Code exited with code %d", proc.returncode)
        sys.exit(proc.returncode)


main()
