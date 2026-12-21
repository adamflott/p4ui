#!/usr/bin/env python3
"""Drive the actual binary through a PTY and submit to a disposable p4d.

Requires Unix, Python 3, p4, p4d, and `cargo build` first. Does not open a port.
"""
import fcntl
import json
import os
from pathlib import Path
import pty
import selectors
import shutil
import signal
import shlex
import struct
import subprocess
import sys
import tempfile
import termios
import time


def main():
    binary = Path(__file__).resolve().parents[1] / "target/debug/p4ui"
    with tempfile.TemporaryDirectory(prefix="p4ui-pty-") as tmp:
        root = Path(tmp)
        server, ws = root / "server", root / "workspace"
        server.mkdir()
        ws.mkdir()
        daemon = shutil.which("p4d")
        assert daemon, "p4d must be installed"
        port = f"rsh:{daemon} -r {server} -L {server}/log -i"
        env = {k: v for k, v in os.environ.items() if not k.startswith("P4")}
        editor = root / "editor.py"
        editor_input = root / "editor-input"
        editor_received = root / "editor-received"
        editor.write_text("import pathlib,sys\np=pathlib.Path(sys.argv[1])\n"
                          f"marker=pathlib.Path({str(editor_input)!r})\n"
                          f"if marker.exists():\n pathlib.Path({str(editor_received)!r}).write_text(sys.stdin.readline());marker.unlink()\n"
                          "if p.suffix=='.txt': p.write_text('UPDATED CONTENT\\n')\n"
                          "if p.suffix=='.p4s': p.write_text(p.read_text().replace('initial spec', 'edited through p4ui'))\n")
        env.update(P4CONFIG=".p4ui-no-config", P4ENVIRO=str(root / "env"),
                   P4TICKETS=str(root / "tickets"), P4TRUST=str(root / "trust"),
                   TERM="xterm-256color", P4EDITOR=shlex.join([sys.executable, str(editor)]),
                   VISUAL="true", EDITOR="true")
        args = ["-p", port, "-u", "tester", "-c", "test", "-d", str(ws)]

        def p4(*cmd, form=None):
            return subprocess.run(["p4", *args, *cmd], input=form, env=env,
                                  text=True, capture_output=True, check=True).stdout

        p4("info")  # Initialize before overriding secure defaults in this private fixture.
        for setting in ("security=0", "dm.user.noautocreate=0",
                        "dm.user.setinitialpasswd=1", "dm.user.hideinvalid=0"):
            subprocess.run([daemon, "-r", str(server), f"-cset {setting}"], check=True)
        p4("client", "-i", form=f"Client: test\nOwner: tester\nDescription:\n\tinitial spec\nRoot: {ws}\nView:\n\t//depot/... //test/...\n")
        (ws / "hello.txt").write_text("hello from a real terminal\n")
        config = root / "config.toml"
        config.write_text("refresh_seconds = 0\n")
        master, slave = pty.openpty()
        before = termios.tcgetattr(slave)
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 36, 140, 0, 0))
        process = subprocess.Popen([str(binary), *args, "--config", str(config)], env=env,
                                   stdin=slave, stdout=slave, stderr=slave, start_new_session=True)
        selector = selectors.DefaultSelector()
        selector.register(master, selectors.EVENT_READ)

        def wait_for(*markers, timeout=10):
            """Match only new PTY output, including markers split across reads."""
            deadline = time.monotonic() + timeout
            output = bytearray()
            while missing := [marker for marker in markers if marker not in output]:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not selector.select(remaining):
                    raise AssertionError(f"Timed out waiting for {missing!r}: {output[-1500:]!r}")
                data = os.read(master, 65536)
                if not data:
                    raise AssertionError(f"PTY closed waiting for {missing!r}: {output[-1500:]!r}")
                output.extend(data)
                if b"\x1b[6n" in output[-len(data) - 3:]:
                    os.write(master, b"\x1b[1;1R")

        def send(keys, *markers):
            os.write(master, keys)
            if markers:
                wait_for(*markers)

        try:
            wait_for(b"Offline / untracked", b"hello.txt")
            # Edit the current client spec using the real terminal/editor path.
            send(b"C", b"\x1b[?1049l", b"\x1b[?1049h", b"Save the edited client specification for test")
            assert "initial spec" in p4("client", "-o", "test"), "Saved before confirmation"
            # Wait for the post-command refresh before starting another mutation.
            send(b"y", b"Command result", b"items")
            assert "edited through p4ui" in p4("client", "-o", "test")
            send(b"\r")
            send(b"A", b"Confirm operation")
            send(b"y", b"Command result", b"items")
            send(b"\r")
            # Open configured editor on a file and restore the TUI.
            editor_input.touch()
            send(b"o", b"\x1b[?1049l")
            # The first frame after the editor may still show the old preview.
            send(b"editor stdin check\n", b"\x1b[?1049h", b"UPDATED")
            assert editor_received.read_text() == "editor stdin check\n", "UI consumed editor keystrokes"
            send(b"c", b"Submit DEFAULT")
            send(b"First submit through p4ui")
            send(b"\x13", b"Submit ALL")  # Ctrl-S accepts multiline input.
            send(b"y", b"Submitted", b"change", b"items")
            send(b"\r")
            send(b"2", b"First submit through p4ui")
            send(b"\r", b"hello.txt")
            send(b"\x1b", b"Log")
            send(b"?", b"Help")
            send(b"\x1b", b"Diff")
            send(b"q", b"\x1b[?1049l")
            process.wait(timeout=5)
            assert process.returncode == 0
            assert termios.tcgetattr(slave) == before, "terminal settings were not restored"
            history = p4("-ztag", "-Mj", "changes", "-s", "submitted")
            assert "First submit through p4ui" in history
            status = subprocess.run([str(binary), *args, "--status", "--config", str(config)],
                                    env=env, text=True, capture_output=True, check=True)
            assert json.loads(status.stdout)["items"] == []
            # Handled termination must restore raw mode as well as a normal quit.
            process = subprocess.Popen([str(binary), *args, "--config", str(config)], env=env,
                                       stdin=slave, stdout=slave, stderr=slave, start_new_session=True)
            wait_for(b"Offline / untracked")
            process.send_signal(signal.SIGTERM)
            wait_for(b"\x1b[?1049l")
            process.wait(timeout=5)
            assert process.returncode == 0
            assert termios.tcgetattr(slave) == before, "SIGTERM did not restore terminal settings"
            print("PTY workflow passed: client spec → reconcile → editor → submit → history/help → quit; terminal restored")
        finally:
            if process.poll() is None:
                process.send_signal(signal.SIGTERM)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            selector.close()
            os.close(master)
            os.close(slave)


if __name__ == "__main__":
    main()
