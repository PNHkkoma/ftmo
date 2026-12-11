def build_model(seed=42, n_jobs=8):
    from lightgbm import LGBMClassifier

    return LGBMClassifier(
        n_estimators=400,
        learning_rate=0.03,
        num_leaves=31,
        max_depth=8,
        min_child_samples=80,
        subsample=0.8,
        colsample_bytree=0.8,
        reg_lambda=1,
        random_state=seed,
        n_jobs=n_jobs,
        verbosity=-1,
    )
