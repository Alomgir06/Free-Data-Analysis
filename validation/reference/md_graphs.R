# Simulated MD output (not a real protein) and independent summaries of it.
options(digits = 17)
out <- character()
ref <- function(case, ...) { v <- list(...); for (k in names(v)) out <<- c(out, paste(case, k, format(as.numeric(v[[k]]), digits = 17), sep = "\t")) }
dir.create("/tmp/data", showWarnings = FALSE)
set.seed(20)
walk <- function(n, sd) as.numeric(stats::filter(rnorm(n, 0, sd), 0.9, "recursive"))
tm <- seq(0, 100000, by = 100); n <- length(tm)
rise <- function(level, tau) level * (1 - exp(-tm / tau))
sets <- list(
  rmsd = data.frame(tm, abs(rise(0.24, 5000) + walk(n, 0.006)), abs(rise(0.17, 3000) + walk(n, 0.004))),
  rg = data.frame(tm, 1.52 + walk(n, 0.003), 1.49 + walk(n, 0.002)),
  sasa = data.frame(tm, 74 - rise(3, 8000) + walk(n, 0.45), 70 - rise(2, 8000) + walk(n, 0.4)))
# window of 1 ns at 100 ps spacing: 10 frames, made odd (11)
top <- function(x) max(stats::filter(x, rep(1 / 11, 11)), na.rm = TRUE)
i <- 163
for (k in names(sets)) {
  d <- round(sets[[k]], 4); u <- if (k == "sasa") "nm\u00b2" else "nm"
  names(d) <- c("Time (ps)", paste0(c("Protein", "Complex"), " (", u, ")"))
  con <- file(paste0("/tmp/data/md_", k, ".csv"), "w", encoding = "UTF-8"); write.csv(d, con, row.names = FALSE); close(con)
  s <- d[d[[1]] >= 20000, ]; a <- s[[2]]; b <- s[[3]]
  v <- list(paste0("md", i), mean = mean(a), sd = sd(a), low = min(a), high = max(a), frames = length(a), begin = 20, end = 100,
    m = mean(b), s = sd(b), t = top(d[[2]]), t2 = top(d[[3]]))
  names(v)[9:12] <- paste0("@0/", c(1, 1, 0, 1), "/", c("Mean", "SD", "Highest running average", "Highest running average"), " (", u, ")")
  do.call(ref, v); i <- i + 1
}
# Files laid out as GROMACS writes them
xvg <- function(name, d, xlab, ylab, legends = NULL) writeLines(c("# This file was created by a test script in the layout of GROMACS",
  '@    title "Example"', paste0('@    xaxis  label "', xlab, '"'), paste0('@    yaxis  label "', ylab, '"'), "@TYPE xy",
  if (length(legends)) c("@ view 0.15, 0.15, 0.75, 0.85", "@ legend on", sprintf('@ s%d legend "%s"', seq_along(legends) - 1, legends)),
  apply(d, 1, function(r) paste(sprintf("%12.7f", r), collapse = " "))), file.path("/tmp/data", name))
back <- function(name) { l <- readLines(file.path("/tmp/data", name)); read.table(text = l[!grepl("^[#@&]", l)]) }
g <- function(m, s) m + walk(80, s); ts <- (0:79) * 10
xvg("apo.xvg", cbind(ts, g(0.2, 0.01)), "Time (ps)", "RMSD (nm)")
xvg("holo.xvg", cbind(ts, g(0.15, 0.01))[1:60, ], "Time (ps)", "RMSD (nm)")
xvg("gyrate.xvg", cbind(ts, g(1.5, .01), g(1.2, .01), g(1.3, .01), g(1.1, .01)), "Time (ps)", "Rg (nm)", c("Rg", "Rg\\sX\\N", "Rg\\sY\\N", "Rg\\sZ\\N"))
xvg("area.xvg", cbind(ts / 1000, g(70, .5)), "Time (ns)", "Area (nm\\S2\\N)", "Total")
a <- back("apo.xvg"); h <- back("holo.xvg")
ref("md163_xvg", mean = 10 * mean(a$V2), sd = 10 * sd(a$V2), end = .79, "@0/1/Mean (\u00c5)" = 10 * mean(h$V2), "@0/1/Frames" = 60, "@0/1/To (ns)" = .59)
y <- back("gyrate.xvg"); ref("md164_xvg", mean = mean(y$V2), sd = sd(y$V2), "@0/1/Mean (nm)" = mean(y$V3))
z <- back("area.xvg"); z <- z[z$V1 >= .3, ]; ref("md165_xvg", mean = 100 * mean(z$V2), sd = 100 * sd(z$V2), frames = nrow(z))
