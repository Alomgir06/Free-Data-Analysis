import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from rda import Result, AnalysisError, data, multi, reg, theme, util


def run(df, p):
    y, xs, a, seed, trees = p["y"], reg.names(p, "predictors", "predictor"), util.alpha_of(p), int(p.get("seed", 1)), int(p.get("trees", 500))
    kind = p.get("task", "class") == "class"
    res = Result("Random forest " + ("classification" if kind else "regression"))
    d = data.complete(df, [y, *xs], res, [] if kind else [y])
    if len(d) < 20:
        raise AnalysisError("too_few_rows", f"At least 20 complete rows are needed; there are {len(d)}.")
    if len(d) > 10000:
        raise AnalysisError("too_many_rows", f"This analysis can take at most 10000 rows in a browser; there are {len(d)}.")
    X, src = multi.one_hot(d, xs)
    X = X.astype(np.float32)
    n, m = X.shape
    if kind:
        if pd.api.types.is_numeric_dtype(d[y]) and d[y].nunique() > 15:
            raise AnalysisError("task", f"'{y}' holds {d[y].nunique()} different numbers. Please set the outcome to 'A number'.")
        t, names = multi.classes(d[y], y)
        tries = max(1, int(np.sqrt(m)))
        f = RandomForestClassifier(trees, max_features=tries, random_state=seed)
    else:
        t = d[y].to_numpy(float)
        if np.ptp(t) == 0:
            raise AnalysisError("constant", f"'{y}' has the same value in every row.")
        tries = max(1, m // 3)
        f = RandomForestRegressor(trees, max_features=tries, min_samples_split=6, random_state=seed)
    f.fit(X, t)
    res.step(f"Every tree was grown on a random sample of the rows, drawn with replacement (seed {seed}), and judged on the rows it did not see.")
    # Votes of the trees that did not see a row, and the loss when one predictor is shuffled among those rows.
    rng = np.random.default_rng(seed)
    votes, seen = np.zeros((n, len(names) if kind else 1)), np.zeros(n)
    loss = np.zeros((trees, len(xs)))
    for i, (e, used) in enumerate(zip(f.estimators_, f.estimators_samples_)):
        out = np.setdiff1d(np.arange(n), used)
        if len(out) == 0:
            continue
        tree = e.tree_
        say = (lambda Q: tree.predict(Q).argmax(1)) if kind else (lambda Q: tree.predict(Q)[:, 0])
        miss = (lambda g: (g != t[out]).mean()) if kind else (lambda g: ((g - t[out]) ** 2).mean())
        Q = X[out]
        g = say(Q)
        seen[out] += 1
        if kind:
            votes[out, g] += 1
        else:
            votes[out, 0] += g
        for j, c in enumerate(xs):
            W = Q.copy()
            q = src == c
            W[:, q] = Q[rng.permutation(len(out))][:, q]
            loss[i, j] = miss(say(W)) - miss(g)
    ok = seen > 0
    imp, se = loss.mean(0), loss.std(0, ddof=1) / np.sqrt(trees)
    top = np.argsort(-imp, kind="stable")
    word = "Loss of accuracy when shuffled, points" if kind else "Rise of squared error when shuffled"
    scale = 100 if kind else 1
    tab = pd.DataFrame({"Predictor": [xs[i] for i in top], word: scale * imp[top], "SE over trees": scale * se[top]})
    res.num(y=y, n=n, trees=trees, mtry=tries, top=xs[top[0]], conf=100 * (1 - a))
    if kind:
        g = votes[ok].argmax(1)
        M, o, each = multi.judge(t[ok], g, names, a)
        res.num(**{k: v for k, v in o.items() if k != "n"})
        res.flag(**{"class": True}, poor=o["acc_low"] <= o["base"])
    else:
        g = votes[ok, 0] / seen[ok]
        mse = ((g - t[ok]) ** 2).mean()
        r2 = 100 * (1 - mse / t[ok].var())
        res.num(r2=r2, rmse=np.sqrt(mse))
        res.flag(**{"class": False}, poor=r2 < 10)
        res.table("Out-of-bag performance", util.one_row(**{"R squared %": r2, "RMSE": np.sqrt(mse), "Mean absolute error": np.abs(g - t[ok]).mean()}))
    fig, ax = theme.new(4.8, max(2.2, 0.32 * min(len(xs), 25) + 1.2))
    s = tab.iloc[:25][::-1]
    ax.barh(range(len(s)), s[word], xerr=s["SE over trees"], color=theme.COLORS[0], alpha=0.6, capsize=2)
    ax.set_yticks(range(len(s)), s["Predictor"])
    ax.axvline(0, color="black", linewidth=0.8)
    ax.set_xlabel(word)
    res.table("Importance", tab)
    res.figure("importance", "Importance of each predictor", fig)
    if kind:
        multi.report(res, M, o, each, names)
    else:
        fig = reg.scatter(t[ok], g, f"Observed {y}", f"Predicted {y} (out-of-bag)")
        ends = [min(t.min(), g.min()), max(t.max(), g.max())]
        fig.axes[0].plot(ends, ends, color="black", linewidth=0.8, linestyle="--")
        res.figure("prediction", "Observed and predicted", fig)
    if not ok.all():
        res.note(f"{int((~ok).sum())} rows were used by every tree and could not be judged. Use more trees.")
    res.note("A forest involves chance. With another random number or program the values shift a little; more trees make them steadier.")
    if len(xs) > 1:
        res.note("Predictors that carry the same information share their importance, so each can look weaker than it is.")
    return res
