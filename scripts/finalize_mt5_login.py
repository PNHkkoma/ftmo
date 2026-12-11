"""Remove the bootstrap plaintext password after MT5 has saved the account.

After running, restart MT5 and verify authorization from its saved account store.
Does not print or copy the password into any backup/log.
"""

import os
from pathlib import Path

terminal = Path("/home/ftmodeploy/.mt5/drive_c/MT5")
path = terminal / "ftmo-startup.ini"
rows = path.read_text(encoding="utf-8").splitlines()
filtered = [row for row in rows if row.partition("=")[0].strip().lower() != "password"]
filtered = ["Enabled=0" if row == "Enabled=1" else row for row in filtered]
temporary = path.with_suffix(".ini.tmp")
descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
    handle.write("\n".join(filtered) + "\n")
os.replace(temporary, path)
print("PLAINTEXT_BOOTSTRAP_PASSWORD_REMOVED; restart and verify saved login")
