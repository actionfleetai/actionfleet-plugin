---
name: work-task
description: Use when asked to pick up, do, resume, stop or report an Actionfleet Ship (a tracked task). The server's work guide has the steps.
---

# Work on a Ship

The Actionfleet server says how to work a Ship, and that changes with its tools, so this skill
points to the server instead of repeating it.

1. Check that this session actually has Actionfleet's `bootstrap` tool before making edits or
   opening a PR for any Ship. If it is missing, stop, tell the person how to connect or sign in
   (this plugin's setup skill; in cloud or remote sessions, start a new conversation after
   connecting), and wait for their go-ahead before doing untracked work.
2. Not bootstrapped in this session yet? Call `bootstrap` first, passing `plugin_version` from
   `../setup/references/installation.json` (this plugin's setup skill has the steps). If its answer
   says this plugin is outdated, tell the person to update the Actionfleet plugin.
3. Read `get_guide('work')` and follow it. It comes from the server, so it names the tools this
   session has. Where it differs from this plugin, an older note or memory, follow the server.
4. Keep every Ship you touch current: check its live claim and Stop state before writing, crew it
   before editing, attach its PR proof as soon as you open a PR, mark it blocked if you need a
   person or missing access, and submit a report with exact source and test evidence when done so
   no Ship stays stranded underway.
5. Follow the target repository's source and commit identity policy. Never replace the user's Git
   identity with an agent's to satisfy a hook or a Verified badge.

Name Ships to people by their Ship id (SHIP-12). A person verifies a reported Ship; never verify
your own work.
