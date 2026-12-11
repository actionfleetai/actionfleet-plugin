#!/usr/bin/env python3
"""Ask a real Antigravity CLI (agy) what it loads from each package: its own manifest, one MCP server and the skills,
and from each add-on: its skills and no MCP server. Then install each into a throwaway HOME and list what it installed.
Never signs in or connects an account."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from build import ADDONS  # noqa: E402
from catalog import profiles  # noqa: E402

MANIFEST = '.antigravity-plugin/plugin.json'
# Files Antigravity reports as unused on purpose: they are Claude Code's, Codex's and the shadowed portable manifest.
EXPECTED_WARNINGS = {'.mcp.json', 'mcp.json', 'plugin.json'}


def agy_json(agy, home, *args, timeout=120):
    run = subprocess.run([agy, 'plugin', *args, '--json'], env={**os.environ, 'HOME': home}, cwd=home,
                         capture_output=True, text=True, timeout=timeout)
    try:
        return json.loads(run.stdout)
    except json.JSONDecodeError:
        raise ValueError(f"agy plugin {' '.join(args)}: no JSON (exit {run.returncode}): {run.stderr.strip()[-300:]}")


def skills_of(name):
    if name in ADDONS:
        return sorted({path.split('/')[1] for path in ADDONS[name] if path.startswith('skills/')})
    return ['coordinate', 'setup', 'work-task']


def problems(name, report, servers):
    found = []
    if report.get('manifest') != MANIFEST:
        found.append(f"{name}: Antigravity reads {report.get('manifest')}, expected {MANIFEST}")
    if report.get('name') != name:
        found.append(f"{name}: Antigravity names it {report.get('name')}")
    components = report.get('components') or {}
    if components.get('mcpServers') != servers:
        found.append(f"{name}: Antigravity loads {components.get('mcpServers')} MCP servers, expected {servers}")
    if components.get('skills') != len(skills_of(name)):
        found.append(f"{name}: Antigravity loads {components.get('skills')} skills, expected {len(skills_of(name))}")
    for finding in report.get('findings') or []:
        severity, file = finding.get('severity'), finding.get('file')
        if severity == 'error' or severity == 'warning' and file not in EXPECTED_WARNINGS:
            found.append(f"{name}: {severity} in {file}: {finding.get('message')}")
    return found


def installed_problems(name, plugins):
    plugin = next((p for p in plugins if p.get('name') == name), None)
    if not plugin:
        return [f'{name}: agy plugin install did not install it']
    if not plugin.get('enabled') or sorted(plugin.get('skills') or []) != skills_of(name):
        return [f"{name}: installed with skills {sorted(plugin.get('skills') or [])}, enabled {plugin.get('enabled')}"]
    return []


def check(agy='agy', root=ROOT):
    names = [p['name'] for p in profiles()]
    found = []
    with tempfile.TemporaryDirectory() as home:
        for name in names + list(ADDONS):
            package = str(Path(root) / 'packages' / name)
            report = agy_json(agy, home, 'validate', package)
            servers = 0 if name in ADDONS else 1
            found += problems(name, report, servers)
            print(f"{name}: {report.get('manifest')}, MCP servers {(report.get('components') or {}).get('mcpServers')}, "
                  f"skills {(report.get('components') or {}).get('skills')}")
            install = subprocess.run([agy, 'plugin', 'install', package], env={**os.environ, 'HOME': home}, cwd=home,
                                     capture_output=True, text=True, timeout=120)
            if install.returncode:
                found.append(f'{name}: agy plugin install failed: {install.stderr.strip()[-300:]}')
        listed = agy_json(agy, home, 'list')
        found += [line for name in names + list(ADDONS) for line in installed_problems(name, listed)]
    return found


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--agy', default='agy', help='Antigravity CLI command (default: agy on PATH)')
    args = parser.parse_args()
    found = check(args.agy)
    if found:
        parser.exit(1, '\n'.join(found) + '\n')
