#!/usr/bin/env python3
"""Write every client manifest from one place. Run after changing a skill, the version or a description."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = "1.1.1"
MARKETPLACE = "testing-skills"
PLUGIN = "testing"
AUTHOR = "Muhammed Bilal Benli"
REPOSITORY = "https://github.com/mbilalbenli/testing-skills"
SUMMARY = "Run the right tests once: impact analysis, lean runs, E2E permission rules and a safe local test launcher."
PROMPT = "Which tests does my current change need? Explain why, then run only the ones that have no valid pass."


def write(path, data):
    target = ROOT / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def skill_files(folder):
    return sorted(p for p in folder.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.name != ".DS_Store")


def main():
    base = {"name": PLUGIN, "version": VERSION, "description": SUMMARY}
    full = {**base, "author": {"name": AUTHOR}, "repository": REPOSITORY, "license": "MIT", "skills": "./skills/"}
    home = f"plugins/{PLUGIN}"

    write(".claude-plugin/marketplace.json", {
        "name": MARKETPLACE, "owner": {"name": AUTHOR}, "metadata": {"description": SUMMARY, "version": VERSION},
        "plugins": [{"name": PLUGIN, "source": f"./{home}", "description": SUMMARY, "version": VERSION}]})
    # Muse Code reads this manifest too and accepts only a list here.
    write(f"{home}/.claude-plugin/plugin.json", {**full, "skills": ["./skills/"]})

    write(".agents/plugins/marketplace.json", {
        "name": MARKETPLACE, "interface": {"displayName": "Testing Skills"},
        "plugins": [{"name": PLUGIN, "source": {"source": "local", "path": f"./{home}"},
                     "policy": {"installation": "AVAILABLE", "authentication": "ON_USE"},
                     "category": "Developer Tools"}]})
    write(f"{home}/.codex-plugin/plugin.json", {**full, "interface": {
        "displayName": "Testing Skills", "shortDescription": SUMMARY, "developerName": AUTHOR,
        "category": "Developer Tools", "capabilities": ["Read", "Write"], "defaultPrompt": [PROMPT]}})

    write(f"{home}/plugin.json", {"$schema": "https://antigravity.google/schemas/v1/plugin.json", **base})

    # OpenCode reads this as an HTTP catalog. The version changes with the content, so clients fetch updates.
    skills = []
    for folder in sorted(p.parent for p in (ROOT / home / "skills").glob("*/SKILL.md")):
        digest, names = hashlib.sha256(), []
        for path in skill_files(folder):
            name = path.relative_to(folder).as_posix()
            names.append(name)
            digest.update(name.encode() + b"\0" + path.read_bytes() + b"\0")
        skills.append({"name": folder.name, "version": f"{VERSION}-{digest.hexdigest()[:12]}", "files": names})
    write(f"{home}/skills/index.json", {"skills": skills})


if __name__ == "__main__":
    main()
