#!/usr/bin/env python3
"""Generate complete Codex/Claude/Cursor/Antigravity packages: the core plugin from one public source, and skills-only add-ons."""
import argparse
import json
from pathlib import Path
import shutil
from urllib.parse import urlsplit
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'plugins/actionfleet'
# The skills name only bootstrap and get_guide and defer to the server's guides, so no tool list is packaged.
FILES = {'plugin.json', 'skills/setup/SKILL.md', 'skills/work-task/SKILL.md', 'skills/coordinate/SKILL.md'}
ICON = 'assets/icon.png'  # Each profile's render of icons/ship.svg (scripts/icons.py).
# Opt-in add-ons: one plugin per skill, so each host's install is the opt-in, with each add-on's reviewed files. They
# carry no MCP server, so they are safe beside a claude.ai connector or the core plugin and never another crew device.
ADDONS = {
    'extras': {'plugin.json',
               'skills/skill-cards/SKILL.md', 'skills/skill-cards/references/sources.md',
               'skills/skill-cards/scripts/check_card.py',
               'skills/session-titles/SKILL.md', 'skills/session-titles/scripts/title.py',
               'skills/commit-messages/SKILL.md', 'skills/commit-messages/scripts/commit.py'},
}
ADDON_ICON = ROOT / 'icons/actionfleet.png'  # Add-ons don't depend on an environment, so they use the brand's icon.
PLUGIN_SCHEMA = 'https://agent-plugins.org/schemas/1.0.0/plugin.schema.json'
MCP_SCHEMA = 'https://agent-plugins.org/schemas/1.0.0/mcp.schema.json'
ANTIGRAVITY_SCHEMA = 'https://antigravity.google/schemas/v1/plugin.json'
# Antigravity names a plugin's tools mcp_<plugin>_<server>_<tool> within 64 characters, so its server key is short.
ANTIGRAVITY_SERVER = 'fleet'


def endpoint(value):
    parsed = urlsplit(value)
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password
            or parsed.query or parsed.fragment or parsed.path.rstrip('/') != '/mcp'):
        raise ValueError('Supply the verified HTTPS /mcp endpoint without credentials or query parameters.')
    _ = parsed.port  # Reject malformed ports.
    return value.rstrip('/')


def encoded(value):
    return (json.dumps(value, indent=2) + '\n').encode()


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(encoded(value))


def reviewed(source, files):
    actual = {p.relative_to(source).as_posix() for p in source.rglob('*') if p.is_file()}
    if actual != files or any(p.is_symlink() for p in source.rglob('*')):
        raise ValueError('Plugin source must contain only the reviewed public manifest and skills, with no symlinks.')


def manifests(manifest, mcp):
    """Each host's manifest. mcp links Codex to the package's server; onboarding is named only where set.

    plugin.json is the portable Agent Plugins manifest (agent-plugins.org) that Codex (0.147 and later) reads; its
    skills come from skills/ and its server from mcp.json. Codex then ignores .codex-plugin/plugin.json, which stays
    for older Codex. Antigravity reads .antigravity-plugin/plugin.json first and its server from mcp_config.json
    (mcp.json only behind a flag). Claude Code and Cursor read their own folders."""
    common = {k: manifest[k] for k in ('name', 'version', 'description', 'author', 'homepage', 'repository', 'license', 'keywords')}
    openai = manifest['extensions']['com.openai']
    interface = {**openai['interface'], 'composerIcon': './' + ICON, 'logo': './' + ICON}
    onboarding = {'onboardingSkill': openai['onboardingSkill']} if 'onboardingSkill' in openai else {}
    portable = {'$schema': PLUGIN_SCHEMA, **common, 'extensions': {'com.openai': {**onboarding, 'interface': interface}}}
    codex = {**common, 'skills': './skills/', **({'mcpServers': './.mcp.json'} if mcp else {}), 'interface': interface}
    if onboarding:
        codex['extensions'] = {'com.openai': onboarding}
    antigravity = {'$schema': ANTIGRAVITY_SCHEMA, 'name': common['name'], 'displayName': openai['interface']['displayName'],
                   'description': common['description'], 'version': common['version'], 'logo': ICON,
                   'suggestedPrompts': openai['interface']['defaultPrompt'][:3],
                   **{k: common[k] for k in ('author', 'homepage', 'repository', 'license', 'keywords')}}
    # Claude Code ignores icon; Anthropic's directory reads it for the listing.
    return {'plugin.json': portable, '.codex-plugin/plugin.json': codex, '.claude-plugin/plugin.json': {**common, 'icon': './' + ICON},
            '.cursor-plugin/plugin.json': {**common, 'displayName': openai['interface']['displayName'], 'logo': ICON},
            '.antigravity-plugin/plugin.json': antigravity}


def addon(name, source=None):
    """A skills-only add-on package as {path: bytes}: its reviewed skills, license, icon and native manifests."""
    if name not in ADDONS:
        raise ValueError('Unknown add-on.')
    source = Path(source) if source else ROOT / 'plugins' / name
    reviewed(source, ADDONS[name])
    manifest = json.loads((source / 'plugin.json').read_text())
    if manifest['name'] != name:
        raise ValueError('An add-on manifest must carry its own name.')
    files = {p.relative_to(source).as_posix(): p.read_bytes() for p in sorted(source.rglob('*'))
             if p.is_file() and p.relative_to(source).as_posix() != 'plugin.json'}
    files['LICENSE'] = (ROOT / 'LICENSE').read_bytes()
    files[ICON] = ADDON_ICON.read_bytes()
    files.update({path: encoded(value) for path, value in manifests(manifest, mcp=False).items()})
    return files


def build(url, output, source=SOURCE, *, name=None, display_name=None, icon=None):
    url = endpoint(url)
    reviewed(source, FILES)
    output = Path(output)
    if output.exists():
        raise ValueError('Choose a new output directory; existing files are never replaced.')
    manifest = json.loads((source / 'plugin.json').read_text())
    if name:
        if name not in {'actionfleet', 'actionfleet-dev'}:
            raise ValueError('Unknown plugin identity.')
        manifest['name'] = name
    name = manifest['name']
    if display_name:
        manifest['extensions']['com.openai']['interface']['displayName'] = display_name
    plugin = output / 'plugins/actionfleet'
    shutil.copytree(source, plugin)  # manifests() below rewrites the source plugin.json as the package's portable one.
    shutil.copyfile(ROOT / 'LICENSE', plugin / 'LICENSE')
    (plugin / ICON).parent.mkdir()
    shutil.copyfile(icon or ROOT / 'icons' / f'{name}.png', plugin / ICON)
    # One server per package: each connection to the authorized MCP is its own crew device, and it serves the start
    # tools (bootstrap, get_guide) once signed in, so the anonymous /public/mcp stays server-side. The entry is the URL
    # alone: hosts find OAuth and register (DCR) from the server's metadata. Codex 0.177 drops a server that carries
    # an extensions.com.openai.auth block from a Git marketplace install, so none is written.
    write(plugin / 'mcp.json', {'$schema': MCP_SCHEMA, 'mcpServers': {name: {'type': 'streamable-http', 'url': url}}})
    write(plugin / '.mcp.json', {'mcpServers': {name: {'type': 'http', 'url': url}}})
    write(plugin / 'mcp_config.json', {'mcpServers': {ANTIGRAVITY_SERVER: {'serverUrl': url}}})
    for path, value in manifests(manifest, mcp=True).items():
        write(plugin / path, value)
    write(output / '.agents/plugins/marketplace.json', {
        'name': 'actionfleet', 'interface': {'displayName': 'Actionfleet Plugins'},
        'plugins': [{'name': name, 'source': {'source': 'local', 'path': './plugins/actionfleet'},
                     'policy': {'installation': 'AVAILABLE', 'authentication': 'ON_INSTALL'}, 'category': 'Productivity'}],
    })
    write(output / '.claude-plugin/marketplace.json', {
        'name': 'actionfleet', 'owner': {'name': 'Actionfleet'},
        'description': 'Actionfleet harness setup and durable task coordination.',
        'plugins': [{'name': name, 'source': './plugins/actionfleet', 'description': manifest['description']}],
    })
    archive = output / f"{name}-{manifest['version']}.zip"
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as z:
        for file in sorted(p for p in plugin.rglob('*') if p.is_file()):
            info = zipfile.ZipInfo('actionfleet/' + file.relative_to(plugin).as_posix(), date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, file.read_bytes())
    return archive


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mcp-url', required=True)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    try:
        print(build(args.mcp_url, args.output))
    except (ValueError, OSError) as error:
        parser.exit(1, 'Package build refused; verify endpoint, reviewed source and a fresh output directory.\n')
