#!/usr/bin/env python3
"""Emit JSON lines only for selected changes in a directory."""
import argparse
import fnmatch
import json
import os
import stat
import sys
import threading
import time
from pathlib import Path


def snapshot(root, recursive, excludes=(), includes=()):
    result = {}

    def visit(directory):
        with os.scandir(directory) as entries:
            for entry in entries:
                try:
                    info = entry.stat(follow_symlinks=False)
                    key = os.path.relpath(entry.path, root)
                    if any(fnmatch.fnmatchcase(key, pat) or fnmatch.fnmatchcase(entry.name, pat)
                           for pat in excludes):
                        continue
                    if stat.S_ISDIR(info.st_mode):
                        result[key] = ("dir",)
                        if recursive:
                            visit(entry.path)
                    elif stat.S_ISREG(info.st_mode):
                        if includes and not any(fnmatch.fnmatchcase(key, pat) or
                                                fnmatch.fnmatchcase(entry.name, pat) for pat in includes):
                            continue
                        result[key] = ("file", info.st_size, info.st_mtime_ns,
                                       info.st_ctime_ns, info.st_ino)
                    elif stat.S_ISLNK(info.st_mode):
                        result[key] = ("link", os.readlink(entry.path))
                    else:
                        result[key] = ("other", info.st_mode)
                except FileNotFoundError:
                    continue  # Entry disappeared during scan.
    visit(root)
    return result


def changes(before, after, selected):
    events = []
    for path in sorted(before.keys() | after.keys()):
        kind = ("added" if path not in before else
                "removed" if path not in after else
                "modified" if before[path] != after[path] else None)
        if kind in selected:
            events.append({"type": kind, "path": path})
    return events


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--recursive", action="store_true", dest="recursive")
    group.add_argument("--no-recursive", action="store_false", dest="recursive")
    parser.add_argument("--mode", choices=["event", "interval"], default="event")
    parser.add_argument("--interval", type=float)
    parser.add_argument("--events", nargs="+", choices=["added", "modified", "removed"],
                        default=["added", "modified", "removed"])
    parser.add_argument("--exclude", action="append", default=[], metavar="GLOB",
                        help="Exclude matching names or relative paths; repeatable")
    parser.add_argument("--include", action="append", default=[], metavar="GLOB",
                        help="Include matching file names or relative paths; repeatable")
    parser.add_argument("--debounce", type=float, default=0.15,
                        help="Seconds to coalesce event bursts")
    args = parser.parse_args()
    if not 0 <= args.debounce < float("inf"):
        parser.error("--debounce must be finite and nonnegative")
    if args.mode == "interval" and (args.interval is None or not 0 < args.interval < float("inf")):
        parser.error("interval mode requires a finite positive --interval")
    if args.mode == "event" and args.interval is not None:
        parser.error("--interval applies to interval mode")
    root = args.folder.resolve()
    if not root.is_dir():
        parser.error("folder must exist and be a directory")
    wake = threading.Event()
    observer = None
    if args.mode == "event":
        try:
            from watchdog.observers import Observer
            from watchdog.events import FileSystemEventHandler
        except ImportError:
            parser.error("event mode requires watchdog in this Python environment")

        class Handler(FileSystemEventHandler):
            def on_any_event(self, event):
                # Reads during snapshots must not trigger another scan.
                if event.event_type not in ("created", "deleted", "modified", "moved", "closed"):
                    return
                for raw in (event.src_path, getattr(event, "dest_path", "")):
                    if not raw:
                        continue
                    rel = os.path.relpath(raw, root)
                    if rel == ".":
                        if event.event_type in ("deleted", "moved"):
                            wake.set()
                        continue
                    parts = Path(rel).parts
                    if parts and parts[0] == "..":
                        continue
                    # Match excluded ancestors as well as the entry itself.
                    if any(fnmatch.fnmatchcase(str(Path(*parts[:i])), pat) or
                           fnmatch.fnmatchcase(parts[i-1], pat)
                           for i in range(1, len(parts)+1) for pat in args.exclude):
                        continue
                    if not event.is_directory and args.include and not any(
                        fnmatch.fnmatchcase(rel, pat) or fnmatch.fnmatchcase(parts[-1], pat)
                        for pat in args.include
                    ):
                        continue
                    wake.set()
                    break

        observer = Observer()
        observer.schedule(Handler(), str(root), recursive=args.recursive)
        observer.start()
    try:
        previous = snapshot(root, args.recursive, args.exclude, args.include)
        while True:
            if observer:
                # Check observer health without emitting heartbeat messages.
                wake.wait(1)
                if not observer.is_alive() or any(not e.is_alive() for e in observer.emitters):
                    raise RuntimeError("filesystem observer stopped")
                if not wake.is_set():
                    continue
                wake.clear()
                time.sleep(args.debounce)
            else:
                time.sleep(args.interval)
            current = snapshot(root, args.recursive, args.exclude, args.include)
            events = changes(previous, current, set(args.events))
            previous = current
            if events:
                print(json.dumps({"folder": str(root), "changes": events}), flush=True)
    finally:
        if observer:
            observer.stop()
            observer.join()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, RuntimeError) as exc:
        print(f"Watcher stopped: {exc}", file=sys.stderr, flush=True)
        sys.exit(1)
