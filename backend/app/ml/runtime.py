"""Version identity for pickle/joblib models; reject unverified environments."""

import platform
from importlib.metadata import PackageNotFoundError, version

DISTRIBUTIONS = {
    "numpy": ("numpy",),
    "pandas": ("pandas",),
    "scikit-learn": ("scikit-learn",),
    "lightgbm": ("lightgbm",),
    # Both distributions expose the xgboost module. The Linux CPU wheel avoids
    # CUDA/NCCL dependencies while preserving the classifier API.
    "xgboost": ("xgboost", "xgboost-cpu"),
    "joblib": ("joblib",),
}


def runtime_versions() -> dict[str, str]:
    result = {"python": ".".join(platform.python_version_tuple()[:2])}
    for library, distributions in DISTRIBUTIONS.items():
        for distribution in distributions:
            try:
                result[library] = version(distribution)
                break
            except PackageNotFoundError:
                continue
        else:
            result[library] = "MISSING"
    return result


def validate_runtime_versions(recorded: dict[str, str] | None) -> None:
    """Run BEFORE deserialization, including cache hits after model promotion.

    Scikit-learn does not support loading pickles across library versions. Exact
    dependency versions, and Python major/minor, must match the training runtime.
    """
    current = runtime_versions()
    if not isinstance(recorded, dict) or set(recorded) != set(current):
        raise ValueError("MODEL_RUNTIME_VERSIONS_MISSING")
    mismatches = [name for name, actual in current.items() if actual == "MISSING" or recorded.get(name) != actual]
    if mismatches:
        raise ValueError("MODEL_RUNTIME_VERSION_MISMATCH: " + ",".join(sorted(mismatches)))
