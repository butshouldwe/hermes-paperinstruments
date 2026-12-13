"""Mutant control: each Paper Instruments rule the plugin encodes is removed in turn, and the test
suite must fail for every mutant. A suite that passes a mutant does not guard that rule.

Run:  HERMES_AGENT_ROOT=/path/to/hermes-agent python3 scripts/mutant_control.py
Exit 0 only when the unmutated suite passes and every mutant is killed.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MUTANTS = {
    "effort not mapped": ("        effort = ultramarine_effort(reasoning_config)\n",
                          "        return super().build_api_kwargs_extras(reasoning_config=reasoning_config, **context)\n"
                          "        effort = ultramarine_effort(reasoning_config)\n"),
    "medium rounds down": ('EFFORT_OVERRIDES: dict[str, str] = {"medium": "high", ', "EFFORT_OVERRIDES: dict[str, str] = {"),
    "off sends none": ('        return "low"\n    if not effort:', '        return "none"\n    if not effort:'),
    "no prompt cache key": ("    supports_prompt_cache_key=True,\n", ""),
    "no error classifier": ("    classify_api_error=classify_pi_error,\n", ""),
    "concurrency rotates key": ('"retryable": True, "should_rotate_credential": False}',
                                '"retryable": True, "should_rotate_credential": True}'),
    "no context window": ('            "context_window": 1_048_573,\n', ""),
    "no context override": ("        return window if type(window) is int and window > 0 else None",
                            "        return None"),
    "no pricing": ("        rates = _RATES.get((model or \"\").strip())", "        rates = None"),
}


def run_suite(root: Path) -> bool:
    env = {k: v for k, v in os.environ.items() if k != "HERMES_HOME"}
    r = subprocess.run([sys.executable, "-W", "ignore", "-m", "unittest", "discover", "-s", "tests"],
                       cwd=root, env=env, capture_output=True, text=True, timeout=300)
    return r.returncode == 0


def main() -> int:
    if not run_suite(REPO):
        print("SUBJECT: suite fails on the unmutated plugin")
        return 1
    print("SUBJECT: suite passes on the unmutated plugin")
    survivors = []
    for name, (old, new) in MUTANTS.items():
        with tempfile.TemporaryDirectory(prefix="pi-mutant-") as tmp:
            root = Path(tmp) / "plugin"
            shutil.copytree(REPO, root, ignore=shutil.ignore_patterns(".git", "__pycache__", "receipts"))
            src = (root / "__init__.py").read_text()
            if src.count(old) != 1:
                print(f"MUTANT {name}: anchor not found exactly once, harness is stale")
                return 1
            (root / "__init__.py").write_text(src.replace(old, new))
            killed = not run_suite(root)
        print(f"MUTANT {name}: {'killed' if killed else 'SURVIVED'}")
        if not killed:
            survivors.append(name)
    print(f"CONTROL: {len(MUTANTS) - len(survivors)}/{len(MUTANTS)} mutants killed")
    return 1 if survivors else 0


if __name__ == "__main__":
    sys.exit(main())
