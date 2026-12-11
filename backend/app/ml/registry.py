import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.ml import FEATURE_SCHEMA_VERSION


@dataclass(frozen=True)
class ModelArtifact:
    model_id: str
    model_type: str
    path: Path
    threshold: float
    created_at: datetime
    model_hash: str
    runtime_versions: dict[str, str] | None = None


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_champion(root: Path, symbol: str | None = None) -> ModelArtifact:
    root = Path(root)
    if symbol is not None:
        from app.domain.instruments import get_instrument

        get_instrument(symbol)
        root = root / symbol
    registry = json.loads((root / "registry.json").read_text(encoding="utf-8"))
    if not registry.get("champion"):
        raise FileNotFoundError("NO_CHAMPION_MODEL")
    meta_path = root / "champion" / "metadata.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if meta.get("model_id") != registry["champion"]:
        raise ValueError("REGISTRY_MODEL_ID_MISMATCH")
    if symbol is not None and meta.get("symbol") != symbol:
        raise ValueError("MODEL_SYMBOL_MISMATCH")
    if meta["feature_schema_version"] != FEATURE_SCHEMA_VERSION:
        raise ValueError("FEATURE_SCHEMA_MISMATCH")
    if not isinstance(meta.get("artifact"), str) or not re.fullmatch(r"[a-zA-Z0-9_.-]+", meta["artifact"]):
        raise ValueError("INVALID_ARTIFACT_PATH")
    champion_dir = (root / "champion").resolve()
    path = (champion_dir / meta["artifact"]).resolve()
    if path.parent != champion_dir:
        raise ValueError("INVALID_ARTIFACT_PATH")
    digest = sha256(path)
    if digest != meta["model_hash"]:
        raise ValueError("MODEL_HASH_MISMATCH")
    created_at = datetime.fromisoformat(meta["created_at"])
    if created_at.tzinfo is None or created_at > datetime.now(timezone.utc) + timedelta(minutes=5):
        raise ValueError("INVALID_MODEL_TIMESTAMP")
    threshold = float(meta["threshold"])
    if not 0 < threshold < 1:
        raise ValueError("INVALID_MODEL_THRESHOLD")
    return ModelArtifact(
        meta["model_id"],
        meta["model_type"],
        path,
        threshold,
        created_at.astimezone(timezone.utc),
        digest,
        meta.get("runtime_versions"),
    )


def evidence_readiness(root: Path, symbol: str) -> list[str]:
    """Read hash-bound evaluation evidence; missing reports never authorize demo."""
    artifact = load_champion(root, symbol=symbol)
    champion_dir = Path(root) / symbol / "champion"
    meta = json.loads((champion_dir / "metadata.json").read_text(encoding="utf-8"))
    if meta.get("evaluation_report") != "evaluation.json" or not meta.get("evaluation_hash"):
        return ["MODEL_VALIDATION_EVIDENCE_MISSING"]
    report_path = champion_dir / "evaluation.json"
    if not report_path.is_file() or sha256(report_path) != meta["evaluation_hash"]:
        return ["MODEL_EVALUATION_HASH_MISMATCH"]
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if (
        report.get("model_id") != artifact.model_id
        or report.get("model_hash") != artifact.model_hash
        or report.get("symbol") != symbol
        or report.get("eligibility") != meta.get("eligibility")
    ):
        return ["MODEL_EVALUATION_IDENTITY_MISMATCH"]
    eligibility = report.get("eligibility", {})
    blockers = eligibility.get("blockers")
    if not isinstance(blockers, list) or not all(isinstance(item, str) for item in blockers):
        return ["MODEL_VALIDATION_EVIDENCE_INVALID"]
    if eligibility.get("eligible_for_demo") is not True:
        return blockers or ["MODEL_NOT_APPROVED_FOR_DEMO"]
    if blockers:
        return blockers
    # A mutable boolean is not proof. Future promotion must include actual
    # independently generated reports, not merely set eligible_for_demo=true.
    proofs = report.get("verified_evidence", {})
    required = ("walk_forward", "portfolio_replay", "shadow_forward", "quote_side_cost_replay")
    missing = []
    for name in required:
        proof = proofs.get(name, {})
        filename, digest = proof.get("file"), proof.get("sha256")
        if not isinstance(filename, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+\.json", filename):
            missing.append(f"{name.upper()}_EVIDENCE_MISSING")
            continue
        path = champion_dir / filename
        if not path.is_file() or sha256(path) != digest:
            missing.append(f"{name.upper()}_EVIDENCE_HASH_MISMATCH")
            continue
        evidence = json.loads(path.read_text(encoding="utf-8"))
        if evidence.get("model_hash") != artifact.model_hash or evidence.get("passed") is not True:
            missing.append(f"{name.upper()}_EVIDENCE_NOT_PASSED")
    return missing
