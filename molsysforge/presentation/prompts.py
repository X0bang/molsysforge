"""Interactive prompts that never write to machine-readable stdout."""

import sys


def ask(prompt):
    print(prompt, end="", file=sys.stderr, flush=True)
    return input()
