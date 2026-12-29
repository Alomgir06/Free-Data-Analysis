"""The one object every analysis returns."""
import math
import platform
from importlib import metadata


class AnalysisError(Exception):
    """A problem the user can fix. `code` is safe to log; the message may quote
    column names, so it is shown to the user but never sent to the server."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def clean(v):
    """JSON-safe scalar: numpy types become Python types, NaN and inf become None."""
    if hasattr(v, "item"):
        v = v.item()
    if isinstance(v, float) and not math.isfinite(v):
        return None
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    return str(v)


class Result:
    def __init__(self, test):
        self.test = test
        self.numbers = {}
        self.tables = []
        self.figures = []
        self.notes = []
        self.steps = []
        self.flags = {}

    def num(self, **values):
        for k, v in values.items():
            self.numbers[k] = clean(v)

    def table(self, title, frame):
        self.tables.append({
            "title": title,
            "columns": [str(c) for c in frame.columns],
            "rows": [[clean(v) for v in row] for row in frame.itertuples(index=False)],
        })

    def figure(self, id, title, fig):
        self.figures.append({"id": id, "title": title, "fig": fig})

    def note(self, text):
        self.notes.append(text)

    def step(self, text):
        self.steps.append(text)

    def flag(self, **values):
        """Named booleans that choose between template sentences."""
        for k, v in values.items():
            self.flags[k] = bool(v)

    def payload(self, packages):
        versions = {"python": platform.python_version()}
        for p in packages:
            versions[p] = metadata.version(p)
        return {
            "test": self.test, "numbers": self.numbers, "tables": self.tables,
            "figures": [{"id": f["id"], "title": f["title"]} for f in self.figures],
            "notes": self.notes, "steps": self.steps, "flags": self.flags,
            "versions": versions,
        }
