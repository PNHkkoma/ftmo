from importlib.metadata import PackageNotFoundError

import pytest

from app.ml import runtime


def test_cpu_xgboost_distribution_records_same_import_library_identity(monkeypatch):
    def fake_version(distribution):
        if distribution == "xgboost":
            raise PackageNotFoundError(distribution)
        if distribution == "xgboost-cpu":
            return "3.1.2"
        return "1.2.3"

    monkeypatch.setattr(runtime, "version", fake_version)
    versions = runtime.runtime_versions()
    assert versions["xgboost"] == "3.1.2"
    assert "xgboost-cpu" not in versions
    runtime.validate_runtime_versions(versions)


def test_exact_runtime_match_passes():
    versions = runtime.runtime_versions()
    assert "MISSING" not in versions.values()
    runtime.validate_runtime_versions(versions)


def test_runtime_metadata_missing_fails_closed():
    with pytest.raises(ValueError, match="MODEL_RUNTIME_VERSIONS_MISSING"):
        runtime.validate_runtime_versions(None)


def test_sklearn_version_drift_fails_before_model_can_be_loaded():
    versions = runtime.runtime_versions()
    versions["scikit-learn"] = "0.0.0-incompatible"
    with pytest.raises(ValueError, match="MODEL_RUNTIME_VERSION_MISMATCH: scikit-learn"):
        runtime.validate_runtime_versions(versions)


def test_missing_runtime_dependency_never_matches_missing_metadata(monkeypatch):
    def fake_version(distribution):
        raise PackageNotFoundError(distribution)

    monkeypatch.setattr(runtime, "version", fake_version)
    versions = runtime.runtime_versions()
    with pytest.raises(ValueError, match="MODEL_RUNTIME_VERSION_MISMATCH"):
        runtime.validate_runtime_versions(versions)
