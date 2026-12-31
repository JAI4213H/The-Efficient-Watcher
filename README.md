<div align="center">

![The Efficient Watcher — folder monitoring for AI agents](assets/watcher.svg)

**Watch folders. Notify on change. Keep the agent idle in between.**

A portable agent skill for monitoring file additions, modifications and removals.

</div>

## What it does

- Watches folders immediately using Python and `watchdog`, or at a custom interval.
- Asks whether to include subfolders when you haven't specified recursion.
- Supports file patterns, exclusions, event filters and configurable burst coalescing.
- Emits events only when matching changes occur. Idle scans produce no messages.
- Guides the agent to deliver changes through its configured messenger and manage the watch lifecycle.

## Give it to your agent

1. Download or clone this repository.
2. Give your agent the repository folder, including `SKILL.md`, `scripts/` and `requirements.txt`.
3. Ask your agent to install the skill in its supported skills directory, install the Python dependency in its environment, and use its persistent job and messenger integrations.

For a local installation, copy the entire skill folder into your agent's skills directory. For example, with Codex:

```bash
mkdir -p "${CODEX_HOME:-$HOME/.codex}/skills"
mkdir -p "${CODEX_HOME:-$HOME/.codex}/skills/the-efficient-watcher"
cp -R SKILL.md scripts requirements.txt "${CODEX_HOME:-$HOME/.codex}/skills/the-efficient-watcher/"
python3 -m pip install -r "${CODEX_HOME:-$HOME/.codex}/skills/the-efficient-watcher/requirements.txt"
```

Run these commands from the repository root. Use a virtual environment for Python dependencies if your system requires one. For Hermes or another agent, use that agent's configured skills directory and reload skills if needed.

## Ask your agent

> Use The Efficient Watcher to monitor `/home/me/Downloads` for added, modified and removed files. Include subfolders and notify me on my messenger as soon as something changes.

> Watch `/home/me/project` every 5 minutes, without subfolders. Only notify me when Python files change. Exclude `.git` and `__pycache__`.

> Stop watching `/home/me/Downloads`.

If recursion is omitted, the agent should ask whether to include subfolders. If timing is omitted, it should use immediate monitoring.

## Run the watcher directly

From the repository root

```bash
python3 scripts/watch.py /path/to/folder --recursive --mode event
python3 scripts/watch.py /path/to/folder --no-recursive --mode interval --interval 300
python3 scripts/watch.py /path/to/folder --recursive --include '*.py' --exclude .git --events modified
```

The process writes JSON lines to stdout only for changes. Errors go to stderr. Stop it with Ctrl+C. Interval mode uses the standard library. Event mode requires `watchdog`.

## How delivery works

The watcher is a local process. Your agent must keep it running and forward its stdout events to a configured messenger. Messenger credentials and a persistent supervisor are supplied by the host agent. This repository does not include a standalone messenger service.

Interval scans can miss changes that occur and revert between scans. Event mode coalesces bursts and compares snapshots, so very short-lived changes can also be missed. Renames are reported as removal and addition. File detection uses metadata and does not read file contents. Symlinks are not followed during traversal.

## Development

```bash
python3 -m unittest discover -s tests -v
```

See [SKILL.md](SKILL.md) for the agent workflow and [scripts/watch.py](scripts/watch.py) for the implementation.

## Keep watching after the agent session ends

If your agent's command sessions terminate background processes, ask it to
help set up an OS-managed service. Linux supports a systemd user service;
Windows can use Task Scheduler or an approved Windows service wrapper.
For temporary Linux use, nohup and disown may work subject to host policies.

See [Linux and Windows setup](references/persistence.md) for configuration,
stopping instructions and messenger delivery requirements. Interval mode runs
its own timer while the process is alive. Repeatedly launching it from cron
can create duplicate watchers.
