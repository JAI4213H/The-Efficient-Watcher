# Running outside the agent session

Agent tool sessions may terminate child processes when a command ends. If the
host has no durable job runner, explain this limitation and offer an OS-managed
setup. Ask the user to install or run it when the agent lacks authorization or
access. Use the actual absolute paths, user account and watch settings.

## Linux

Prefer a systemd user service where available. Create
`~/.config/systemd/user/efficient-watcher.service` with paths adapted to the
installation. The example watches one folder recursively.

```ini
[Unit]
Description=The Efficient Watcher

[Service]
Type=simple
ExecStart=/home/USER/watcher-venv/bin/python /home/USER/the-efficient-watcher/scripts/watch.py /home/USER/Downloads --recursive --mode event
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
```

Install watchdog in the indicated virtual environment. Then run

```bash
systemctl --user daemon-reload
systemctl --user enable --now efficient-watcher.service
systemctl --user status efficient-watcher.service
journalctl --user -u efficient-watcher.service -f
```

A user service normally follows the user manager's lifetime. For operation
after logout or before login, the host administrator can configure user
lingering or an appropriately restricted system service. Stop with
`systemctl --user disable --now efficient-watcher.service`.

For a temporary session, a user may launch with `nohup` and `disown` from
their own shell, redirecting output to a file outside the watched tree. This
does not provide automatic restart or reboot persistence and may still be
terminated by host session policies.

## Windows

Use Task Scheduler to launch the watcher at user logon, or an approved Windows
service wrapper if it must run before login. Configure the action to run the
absolute path to the virtual environment's `python.exe` with arguments such as

```text
C:\\Users\\Me\\the-efficient-watcher\\scripts\\watch.py C:\\Users\\Me\\Downloads --recursive --mode event
```

Use a real Python executable path and quote each path containing spaces.
Install watchdog into that environment first. Set the task to run under the
intended user, prevent multiple instances, disable the default execution time
limit for a long-running task, and configure restart on failure. Test the task
and its output. Disable and end the task to stop it.

## Delivery on either OS

These examples keep the watcher alive. They do not send messenger messages by
themselves. Configure an authorized host worker to consume the service's stdout
(for example, journal entries on Linux or a protected output file managed by a
Windows wrapper) and forward only JSON change events to the messenger. Keep
credentials outside command arguments and watched directories. Verify the
consumer and destination with a controlled test before promising alerts.
If no consumer is available, explain that alerts cannot be delivered yet.

Interval mode already waits between scans inside the running process. A cron
schedule can launch a supervised one-shot checker if one is separately
implemented. Scheduling this continuous script repeatedly can create duplicate
watchers. A service with `--mode interval --interval 300` is the simpler
option for a five-minute interval.
