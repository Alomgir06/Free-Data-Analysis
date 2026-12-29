from rda import md


def run(df, p):
    return md.time_series(df, p, "Radius of gyration", "Rg")
