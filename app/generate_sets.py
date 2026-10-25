#!/usr/bin/env python3
"""Generate MT5 EA .set files per account from data/input/sets/<name1>/default.set, overridden by data/input/sets/<name1>/<name2>.set."""

import os


DEFAULT_SET_FILENAME = "default.set"
ACCOUNTS_DIR = "/data/input/sets"
OUTPUT_DIR = "/data/output/sets"


def load_overrides(path: str) -> dict[str, str]:
    overrides: dict[str, str] = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith(";") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            overrides[key.strip()] = value.strip()
    return overrides


def render(template_lines: list[str], overrides: dict[str, str]) -> str:
    used_keys: set[str] = set()
    output_lines: list[str] = []
    for line in template_lines:
        stripped = line.rstrip("\n")
        if not stripped.startswith(";") and "=" in stripped:
            key, _, _ = stripped.partition("=")
            key = key.strip()
            if key in overrides:
                stripped = f"{key}={overrides[key]}"
                used_keys.add(key)
        output_lines.append(stripped)

    unused_keys = overrides.keys() - used_keys
    for key in unused_keys:
        print(f"Warning: '{key}' is not a known .set key, ignoring")

    return "\n".join(output_lines) + "\n"


def main() -> None:
    if not os.path.isdir(ACCOUNTS_DIR):
        print(f"Error: No accounts directory at {ACCOUNTS_DIR}")
        return

    for name1 in sorted(os.listdir(ACCOUNTS_DIR)):
        name1_dir = os.path.join(ACCOUNTS_DIR, name1)
        if not os.path.isdir(name1_dir):
            continue

        default_set_path = os.path.join(name1_dir, DEFAULT_SET_FILENAME)
        if not os.path.exists(default_set_path):
            print(f"Warning: No {DEFAULT_SET_FILENAME} in {name1_dir}, skipping")
            continue
        with open(default_set_path, encoding="utf-8") as f:
            template_lines = f.readlines()

        for filename in sorted(os.listdir(name1_dir)):
            if not filename.endswith(".set") or filename == DEFAULT_SET_FILENAME:
                continue
            name2 = filename[: -len(".set")]
            overrides = load_overrides(os.path.join(name1_dir, filename))
            content = render(template_lines, overrides)

            out_dir = os.path.join(OUTPUT_DIR, name2)
            os.makedirs(out_dir, exist_ok=True)
            out_path = os.path.join(out_dir, f"{name1}.set")
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(content)
            print(f"Written: {out_path}")


if __name__ == "__main__":
    main()
