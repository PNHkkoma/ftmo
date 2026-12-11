import importlib.util
import os
import stat
import subprocess
import sys
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
OLD_LOGIN = "11110001"
NEW_LOGIN = "22220002"
SYMBOLS = "EURUSD,USDJPY,XAUUSD,BTCUSD"
TRIAL_FLAGS = ("BtcRuleTrialEnabled", "XauRuleTrialEnabled", "FxRuleTrialEnabled")


def write_env(root, **overrides):
    values = {
        "ALLOWED_ACCOUNTS": OLD_LOGIN,
        "FTMO_STAGE": "FREE_TRIAL",
        "FTMO_ACCOUNT_TYPE": "SWING",
        "FTMO_INITIAL_BALANCE": "50000",
        "EXECUTION_MODE": "DRY_RUN",
        "DEMO_ONLY": "true",
        "LIVE_TRADING": "false",
        "AUTO_PROMOTION": "false",
        "SYMBOL": "EURUSD",
        "SYMBOLS": SYMBOLS,
        "API_SHARED_SECRET": "test-only-api-key-for-local-presets-12345",
        "TRADE_HMAC_SECRET": "test-only-hmac-key-for-local-presets-67890",
    }
    values.update(overrides)
    (root / ".env").write_text(
        "".join(f"{key}={value}\n" for key, value in values.items() if value is not None),
        encoding="utf-8",
    )


def cli(script, root, *args, umask=-1):
    return subprocess.run(
        [sys.executable, "-B", str(SCRIPTS / script), "--root", str(root), *args],
        cwd=root, capture_output=True, text=True, timeout=15, check=False, umask=umask,
    )


def generate(root, *, umask=-1):
    return cli("write_mt5_preset.py", root, "--preset-dir", str(root / "presets"), umask=umask)


def read_preset(root):
    lines = (root / "presets" / "ftmo-demo.set").read_text(encoding="utf-16").splitlines()
    return dict(line.split("=", 1) for line in lines if line)


def assert_preset(root, login, account_type, balance, mode):
    result = generate(root)
    assert result.returncode == 0, result.stderr
    values = read_preset(root)
    assert values["AllowedAccounts"] == login
    assert values["AccountStage"] == "FREE_TRIAL"
    assert values["AccountType"] == account_type
    assert Decimal(values["InitialBalance"]) == balance
    assert values["ExecutionMode"] == mode
    assert values["DemoOnly"] == "true"
    assert values["ExecutionEnabled"] == "false"
    assert all(values[key] == "false" for key in TRIAL_FLAGS)
    assert values["InputSymbols"] == SYMBOLS


def test_explicit_account_change_and_idempotent_rerun(tmp_path):
    write_env(tmp_path, BTC_RULE_TRIAL_ENABLED="true", XAU_RULE_TRIAL_ENABLED="true",
              FX_RULE_TRIAL_ENABLED="true")
    prepare = cli("prepare_server_runtime.py", tmp_path, "--account", NEW_LOGIN,
                  "--stage", "FREE_TRIAL", "--account-type", "STANDARD",
                  "--initial-balance", "100000", "--mode", "SHADOW")
    assert prepare.returncode == 0, prepare.stderr
    prepared = dict(line.split("=", 1) for line in (tmp_path / ".env").read_text(encoding="utf-8").splitlines())
    for flag in ("BTC_RULE_TRIAL_ENABLED", "XAU_RULE_TRIAL_ENABLED", "FX_RULE_TRIAL_ENABLED"):
        assert prepared[flag] == "false"
    assert_preset(tmp_path, NEW_LOGIN, "STANDARD", 100000, "SHADOW")
    again = cli("prepare_server_runtime.py", tmp_path, "--account", NEW_LOGIN)
    assert again.returncode == 0, again.stderr
    assert_preset(tmp_path, NEW_LOGIN, "STANDARD", 100000, "SHADOW")


def test_explicit_legacy_profile_is_supported(tmp_path):
    write_env(tmp_path)
    result = cli("prepare_server_runtime.py", tmp_path, "--account", OLD_LOGIN,
                 "--stage", "FREE_TRIAL", "--account-type", "SWING",
                 "--initial-balance", "50000", "--mode", "DRY_RUN")
    assert result.returncode == 0, result.stderr
    assert_preset(tmp_path, OLD_LOGIN, "SWING", 50000, "DRY_RUN")


@pytest.mark.skipif(os.name != "posix" or os.geteuid() != 0, reason="requires POSIX root")
def test_prepare_preserves_original_env_owner_and_private_mode(tmp_path):
    write_env(tmp_path)
    env_path = tmp_path / ".env"
    os.chown(env_path, 65534, 65533)
    env_path.chmod(0o640)
    result = cli("prepare_server_runtime.py", tmp_path, "--account", OLD_LOGIN)
    assert result.returncode == 0, result.stderr
    metadata = env_path.stat()
    assert (metadata.st_uid, metadata.st_gid) == (65534, 65533)
    assert stat.S_IMODE(metadata.st_mode) == 0o600


@pytest.mark.parametrize("transfer_fails", [False, True], ids=["success", "failure"])
def test_prepare_transfers_env_owner_before_replace(tmp_path, monkeypatch, transfer_fails):
    write_env(tmp_path)
    env_path = tmp_path / ".env"
    previous = env_path.read_bytes()
    temporary = tmp_path / ".env.prepared"
    monkeypatch.syspath_prepend(str(SCRIPTS))
    spec = importlib.util.spec_from_file_location("runtime_prepare", SCRIPTS / "prepare_server_runtime.py")
    prepare = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prepare)
    fstat = os.fstat
    owner = (2244, 7799)
    modes = []
    transfers = []

    def file_stat(fd):
        metadata = fstat(fd)
        if os.path.samestat(metadata, env_path.stat()):
            return SimpleNamespace(st_uid=owner[0], st_gid=owner[1])
        return metadata

    def check_transfer(fd, uid, gid):
        assert env_path.read_bytes() == previous
        assert os.path.samestat(fstat(fd), temporary.stat())
        transfers.append((uid, gid))
        if transfer_fails:
            raise PermissionError("simulated chown failure")

    monkeypatch.setattr(prepare.os, "fstat", file_stat)
    monkeypatch.setattr(prepare.os, "geteuid", lambda: 0, raising=False)
    monkeypatch.setattr(prepare.os, "fchmod", lambda fd, mode: modes.append(mode), raising=False)
    monkeypatch.setattr(prepare.os, "fchown", check_transfer, raising=False)
    monkeypatch.setattr(sys, "argv", ["prepare_server_runtime.py", "--root", str(tmp_path), "--account", OLD_LOGIN])
    if transfer_fails:
        with pytest.raises(PermissionError):
            prepare.main()
        assert env_path.read_bytes() == previous
    else:
        prepare.main()
        assert "EXECUTION_MODE=DRY_RUN" in env_path.read_text(encoding="utf-8")
    assert transfers == [owner]
    assert modes == [0o600]
    assert not temporary.exists()


@pytest.mark.parametrize("profile_args", [
    [],
    ["--account-type", "STANDARD", "--initial-balance", "100000"],
    ["--stage", "FREE_TRIAL", "--initial-balance", "100000"],
    ["--stage", "FREE_TRIAL", "--account-type", "STANDARD"],
])
def test_new_login_never_inherits_previous_profile(tmp_path, profile_args):
    write_env(tmp_path)
    env_path = tmp_path / ".env"
    before = env_path.read_bytes()
    preset = tmp_path / "presets" / "ftmo-demo.set"
    preset.parent.mkdir()
    preset.write_bytes(b"old preset")
    result = cli("prepare_server_runtime.py", tmp_path, "--account", NEW_LOGIN, *profile_args)
    assert result.returncode != 0
    assert "Traceback" not in result.stderr
    assert env_path.read_bytes() == before
    assert preset.read_bytes() == b"old preset"
    assert set(tmp_path.iterdir()) == {env_path, preset.parent}


@pytest.mark.parametrize(("key", "invalid"), [
    ("FTMO_INITIAL_BALANCE", None),
    ("FTMO_INITIAL_BALANCE", "unknown"),
    ("FTMO_INITIAL_BALANCE", "NaN"),
    ("FTMO_INITIAL_BALANCE", "Infinity"),
    ("FTMO_INITIAL_BALANCE", "0"),
    ("FTMO_INITIAL_BALANCE", "-1"),
    ("EXECUTION_MODE", "DEMO_AUTO"),
    ("FTMO_STAGE", "UNKNOWN"),
    ("FTMO_ACCOUNT_TYPE", "UNKNOWN"),
    ("FTMO_STAGE", None),
    ("FTMO_ACCOUNT_TYPE", None),
])
def test_generator_rejects_invalid_config_before_replacing_preset(tmp_path, key, invalid):
    write_env(tmp_path, **{key: invalid})
    preset = tmp_path / "presets" / "ftmo-demo.set"
    preset.parent.mkdir()
    previous = "previous preset\r\n".encode("utf-16")
    preset.write_bytes(previous)
    env_before = (tmp_path / ".env").read_bytes()
    result = generate(tmp_path)
    assert result.returncode != 0
    assert "Traceback" not in result.stderr
    assert preset.read_bytes() == previous
    assert (tmp_path / ".env").read_bytes() == env_before
    assert set(preset.parent.iterdir()) == {preset}


@pytest.mark.skipif(sys.platform != "linux" or os.geteuid() != 0, reason="requires root on Linux")
def test_root_preset_is_private_and_owned_by_the_directory_owner(tmp_path):
    write_env(tmp_path)
    directory = tmp_path / "presets"
    directory.mkdir()
    os.chown(directory, 65534, 65534)
    result = generate(tmp_path, umask=0o777)
    assert result.returncode == 0, result.stderr
    metadata = (directory / "ftmo-demo.set").stat()
    assert (metadata.st_uid, metadata.st_gid) == (65534, 65534)
    assert stat.S_IMODE(metadata.st_mode) == 0o600


@pytest.mark.parametrize("chown_error", [False, True], ids=["transfers-owner", "transfer-failed"])
def test_preset_owner_is_applied_to_the_open_temp_file(tmp_path, monkeypatch, chown_error):
    write_env(tmp_path)
    directory = tmp_path / "presets"
    directory.mkdir()
    destination = directory / "ftmo-demo.set"
    previous = b"original preset"
    destination.write_bytes(previous)
    spec = importlib.util.spec_from_file_location("preset_generator", SCRIPTS / "write_mt5_preset.py")
    generator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generator)
    transfers = []
    modes = []
    real_stat = Path.stat

    def stat_with_fixture_owner(path, *args, **kwargs):
        metadata = real_stat(path, *args, **kwargs)
        if path == directory:
            fields = list(metadata)
            fields[stat.ST_UID], fields[stat.ST_GID] = 4242, 4343
            return os.stat_result(fields)
        return metadata

    def check_transfer(fd, uid, gid):
        assert destination.read_bytes() == previous
        (creating,) = [entry for entry in directory.iterdir() if entry != destination]
        assert os.path.samestat(os.fstat(fd), creating.stat())
        assert stat.S_ISREG(os.fstat(fd).st_mode)
        assert modes == [(fd, 0o600)]
        transfers.append((uid, gid))
        if chown_error:
            raise PermissionError("simulated ownership transfer failure")

    monkeypatch.setattr(generator.os, "geteuid", lambda: 0, raising=False)
    monkeypatch.setattr(generator.os, "fchmod", lambda fd, mode: modes.append((fd, mode)), raising=False)
    monkeypatch.setattr(generator.os, "fchown", check_transfer, raising=False)
    monkeypatch.setattr(Path, "stat", stat_with_fixture_owner)
    monkeypatch.setattr(sys, "argv", ["write_mt5_preset.py", "--root", str(tmp_path), "--preset-dir", str(directory)])
    if chown_error:
        with pytest.raises((PermissionError, SystemExit)):
            generator.main()
        assert destination.read_bytes() == previous
    else:
        generator.main()
        assert read_preset(tmp_path)["AllowedAccounts"] == OLD_LOGIN
    assert transfers == [(4242, 4343)]
    assert set(directory.iterdir()) == {destination}
