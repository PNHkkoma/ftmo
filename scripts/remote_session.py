"""Interactive deployment transport. Credentials stay in memory, never in arguments/files."""

import argparse
import getpass
import json
from pathlib import Path

import paramiko


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", required=True)
    parser.add_argument("--user", default="ftmodeploy")
    parser.add_argument("--port", type=int, default=22)
    args = parser.parse_args()
    client = paramiko.SSHClient()
    client.load_host_keys(str(Path.home() / ".ssh" / "known_hosts"))
    password = getpass.getpass("VPS password (hidden): ")
    client.connect(
        args.host, port=args.port, username=args.user, password=password,
        look_for_keys=False, allow_agent=False, timeout=15, auth_timeout=15, banner_timeout=15,
    )
    del password
    print("SSH_AUTHENTICATED", flush=True)
    try:
        while True:
            try:
                request = json.loads(input())
            except EOFError:
                break
            try:
                action = request.get("action", "exec")
                if action == "exit":
                    break
                if action == "exec":
                    _, out, err = client.exec_command(request["command"], timeout=request.get("timeout", 60))
                    result = {"stdout": out.read().decode("utf-8", errors="replace"),
                              "stderr": err.read().decode("utf-8", errors="replace"),
                              "exit_code": out.channel.recv_exit_status()}
                elif action in {"upload", "download"}:
                    with client.open_sftp() as sftp:
                        if action == "upload":
                            sftp.put(request["local"], request["remote"])
                        else:
                            sftp.get(request["remote"], request["local"])
                    result = {"action": action, "status": "ok"}
                elif action == "configure_demo_login":
                    # Credential is read without terminal echo, never in a command line or JSON response.
                    if request["server"] != "FTMO-Demo":
                        raise ValueError("Only the explicitly requested FTMO-Demo server is permitted")
                    login = str(int(request["login"]))
                    secret = getpass.getpass("FTMO demo password (hidden): ")
                    if any(c in secret for c in "\r\n\x00"):
                        raise ValueError("invalid credential")
                    remote = "/home/ftmodeploy/.mt5/drive_c/MT5/ftmo-startup.ini"
                    with client.open_sftp() as sftp:
                        with sftp.open(remote, "rb") as handle:
                            config = handle.read().decode("utf-8")
                        if "Password=" in config:
                            raise ValueError("Existing credential-bearing startup config must be reviewed first")
                        config = config.replace(
                            "[Common]", f"[Common]\nLogin={login}\nServer=FTMO-Demo\nPassword={secret}", 1
                        )
                        with sftp.open(remote, "wb") as handle:
                            handle.write(config.encode("utf-8"))
                        sftp.chmod(remote, 0o600)
                    del secret, config
                    result = {"action": action, "status": "ok", "note": "remove plaintext after MT5 saves login"}
                else:
                    raise ValueError("unknown action")
                print(json.dumps(result), flush=True)
            except (OSError, ValueError, KeyError, TypeError, paramiko.SSHException) as exc:
                print(json.dumps({"error_type": type(exc).__name__}), flush=True)
    finally:
        client.close()


if __name__ == "__main__":
    main()
