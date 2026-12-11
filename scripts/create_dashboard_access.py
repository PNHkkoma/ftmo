"""Create a separate read-only viewer credential on the VPS; never print it."""

import os
import secrets
from pathlib import Path


def main():
    root = Path("/opt/ftmo")
    path = root / ".env"
    lines = path.read_text(encoding="utf-8").splitlines()
    current = next((line.partition("=")[2] for line in lines if line.startswith("DASHBOARD_VIEW_SECRET=")), "")
    token = current if len(current) >= 32 else secrets.token_urlsafe(48)
    result = [line for line in lines if not line.startswith("DASHBOARD_VIEW_SECRET=")]
    result.append(f"DASHBOARD_VIEW_SECRET={token}")
    temporary = root / ".env.viewer.tmp"
    descriptor = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(result) + "\n")
    os.replace(temporary, path)
    key_file = root / "dashboard-view-key.txt"
    descriptor = os.open(key_file, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600)
    os.chmod(key_file, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(token + "\n")
    print("Read-only viewer configured; key saved privately in /opt/ftmo/dashboard-view-key.txt")


if __name__ == "__main__":
    main()
