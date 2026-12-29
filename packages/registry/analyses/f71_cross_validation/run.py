import warnings
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.spatial.distance import cdist
from rda import Result, AnalysisError, data, multi, reg, util

NAME = {"lda": "Linear discriminant analysis", "logistic": "Logistic regression", "knn": "Nearest neighbours", "forest": "Random forest", "given": "Predictions in the data"}


def predict(model, A, y, B, g, near, seed):
    """Learns from rows A with groups y and returns the group of every row in B."""
    if model == "lda":
        return multi.LDA(A, y, np.bincount(y, minlength=g) / len(y)).posterior(B).argmax(1)
    if model == "logistic":
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            f = sm.GLM(y, sm.add_constant(A, has_constant="add"), family=sm.families.Binomial()).fit(maxiter=50)
        return (f.predict(sm.add_constant(B, has_constant="add")) > 0.5).astype(int)
    if model == "forest":
        from sklearn.ensemble import RandomForestClassifier
        return RandomForestClassifier(300, random_state=seed).fit(A, y).predict(B)
    m, s = A.mean(0), A.std(0, ddof=1)
    s = np.where(s > 0, s, 1)
    D = cdist((B - m) / s, (A - m) / s)
    order = np.argsort(D, axis=1, kind="stable")[:, :near]
    out = np.empty(len(B), int)
    for i, o in enumerate(order):  # a tied vote goes to the tied group with the nearest neighbour
        v = np.bincount(y[o], minlength=g)
        out[i] = next(c for c in y[o] if v[c] == v.max())
    return out


def run(df, p):
    truth, model, a, seed = p["truth"], p.get("model", "lda"), util.alpha_of(p), int(p.get("seed", 1))
    res = Result("Confusion matrix" + ("" if model == "given" else " from cross-validation"))
    k = None
    if model == "given":
        guess = p.get("predicted")
        if not guess:
            raise AnalysisError("column", "Please choose the column that holds the predicted group.")
        d = data.complete(df, [truth, guess], res)
        if len(d) < 2:
            raise AnalysisError("too_few_rows", "At least two complete rows are needed.")
        t, q = reg.labels(d[truth]), reg.labels(d[guess])
        names = list(dict.fromkeys([*reg.labels(d[truth].sort_values()), *reg.labels(d[guess].sort_values())]))
        if not 2 <= len(names) <= 30:
            raise AnalysisError("group_count", f"The two columns need 2 to 30 different groups; they have {len(names)}.")
        if not set(t) & set(q):
            raise AnalysisError("no_shared", "The two columns have no group in common. Check that both use the same words.")
        y, out = (np.array([names.index(v) for v in c]) for c in (t, q))
    else:
        xs = reg.names(p, "predictors", "predictor")
        d = data.complete(df, [truth, *xs], res)
        if len(d) < 10:
            raise AnalysisError("too_few_rows", f"At least 10 complete rows are needed; there are {len(d)}.")
        if len(d) > 5000:
            raise AnalysisError("too_many_rows", f"This analysis can take at most 5000 rows in a browser; there are {len(d)}.")
        y, names = multi.classes(d[truth], truth)
        if model == "logistic" and len(names) != 2:
            raise AnalysisError("two_values", f"Logistic regression needs exactly two groups; '{truth}' has {len(names)}. Please choose another model.")
        X = multi.one_hot(d, xs)[0] if model in ("knn", "forest") else reg.design(d, xs, res)[0].iloc[:, 1:].to_numpy(float)
        k = min(int(p.get("folds", 5)), int(np.bincount(y).min()))
        if k < int(p.get("folds", 5)):
            res.step(f"The smallest group has only {k} rows, so {k} folds were used.")
        res.step(f"Split the rows at random into {k} folds (seed {seed}); every fold was predicted by a model that had not seen it.")
        near = int(p.get("neighbours", 5))
        f, out = multi.folds(y, k, seed), np.empty(len(y), int)
        for i in range(k):
            A = f != i
            if A.sum() < near and model == "knn":
                raise AnalysisError("neighbours", f"A training part has only {int(A.sum())} rows; please use fewer neighbours.")
            out[~A] = predict(model, X[A], y[A], X[~A], len(names), near, seed)
    M, o, each = multi.judge(y, out, names, a)
    low = 100 / len(names)
    res.num(**o, folds=k, model_name=NAME[model], conf=100 * (1 - a))
    res.flag(given=model == "given", poor=o["acc_low"] <= o["base"], uneven=o["base"] > 1.5 * low)
    multi.report(res, M, o, each, names)
    if k:
        res.table("Each fold", pd.DataFrame([{"Fold": i + 1, "Rows": int((f == i).sum()), "Accuracy %": 100 * (out[f == i] == y[f == i]).mean()} for i in range(k)]))
        res.note("If several rows come from the same subject, they can fall into different folds and make the accuracy look too high.")
        res.note("Trying several models or settings and reporting the best one also makes it look too high. Keep a separate set of rows for the final check.")
    return res
