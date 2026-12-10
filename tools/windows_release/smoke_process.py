"""Run a Windows package check and release its child processes on timeout."""

import subprocess


def run_smoke_process(args, *, timeout, **options):
    with subprocess.Popen(args, **options) as process:
        try:
            return process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            # A one-file launcher starts both a bootloader child and the desktop app.
            # Terminate the tree while its root PID still identifies its descendants.
            subprocess.run(["taskkill.exe", "/PID", str(process.pid), "/T", "/F"], check=False)
            if process.poll() is None:
                process.kill()
            raise
