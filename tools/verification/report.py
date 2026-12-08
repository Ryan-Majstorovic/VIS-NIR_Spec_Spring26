"""Embed a run in an offline HTML file. Test code and tracebacks are untrusted text."""
import json
from pathlib import Path


def write_dashboard(data, destination):
    template = Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8")
    encoded = json.dumps(data, ensure_ascii=True).replace("<", "\\u003c")
    destination.write_text(template.replace("{{RESULTS}}", encoded), encoding="utf-8")
