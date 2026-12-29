"""Entry point used by the browser worker, the tests and the downloaded script."""
import importlib.util
import json
from . import edit, theme
from .result import AnalysisError

_last = None


def run(path, df, params, packages, style="journal", prior_steps=()):
    global _last
    spec = importlib.util.spec_from_file_location("analysis", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    theme.use(style)
    res = mod.run(df.copy(), params)
    res.steps = list(prior_steps) + res.steps
    _last = res
    return res


def run_json(path, df, params_json, packages_json, style="journal", steps_json="[]"):
    packages = json.loads(packages_json)
    try:
        res = run(path, df, json.loads(params_json), packages, style, json.loads(steps_json))
        return json.dumps({"ok": True, **res.payload(packages)}, allow_nan=False)
    except AnalysisError as e:
        return json.dumps({"ok": False, "code": e.code, "message": e.message})
    except Exception as e:
        return json.dumps({"ok": False, "code": f"internal_{type(e).__name__}",
                           "message": f"The analysis stopped unexpectedly: {e}"})


def describe_figures():
    return [edit.describe(f["fig"]) for f in _last.figures]


def edit_figure(i, state_json):
    try:
        edit.apply(_last.figures[i]["fig"], json.loads(state_json))
        return json.dumps({"ok": True})
    except AnalysisError as e:
        return json.dumps({"ok": False, "code": e.code, "message": e.message})


def figure_bytes(i, fmt, dpi=300):
    edit.check_size(_last.figures[i]["fig"], fmt, dpi)
    return theme.export(_last.figures[i]["fig"], fmt, dpi)
