# Independent reference values for laboratory curves and field trials. Output: case <TAB> number <TAB> value.
options(digits = 17)
out <- character()
ref <- function(case, ...) { v <- list(...); for (k in names(v)) out <<- c(out, paste(case, k, format(as.numeric(v[[k]]), digits = 17), sep = "\t")) }
save <- function(d, name) write.csv(d, file.path("/tmp/data", paste0(name, ".csv")), row.names = FALSE, na = "")
dir.create("/tmp/data", showWarnings = FALSE)
library(MASS)
# Data sets marked "made up" come from a known curve plus fixed, repeatable scatter.
z <- function(n, s) round(qnorm(((1:n) * 0.6180339887 + s) %% 1 * 0.96 + 0.02), 4)
nf <- function(f, d, start) tryCatch(nls(f, d, start = start, control = nls.control(maxiter = 500, tol = 1e-7, minFactor = 1e-14, nDcentral = TRUE)), error = function(e) stop(deparse1(f), ": ", conditionMessage(e)))
r2 <- function(f, y) 1 - sum(resid(f)^2) / sum((y - mean(y))^2)
aicc <- function(f) { n <- length(resid(f)); k <- length(coef(f)) + 1; n * log(sum(resid(f)^2) / n) + 2 * k + 2 * k * (k + 1) / (n - k - 1) }
tq <- function(f) qt(.975, df.residual(f))
co <- function(f, i, j) unname(summary(f)$coefficients[i, j])

# ---- general curves
bod <- data.frame(Time = BOD$Time, Demand = BOD$demand); save(bod, "bod")
f <- nf(Demand ~ a * (1 - exp(-k * Time)), bod, list(a = 20, k = .5)); lo <- co(f, 2, 1) - tq(f) * co(f, 2, 2); hi <- co(f, 2, 1) + tq(f) * co(f, 2, 2)
ref("c35", r2 = r2(f, bod$Demand), s = sigma(f), ssr = deviance(f), "@0/0/Estimate" = co(f, 1, 1), "@0/0/SE" = co(f, 1, 2), "@0/1/Estimate" = co(f, 2, 1), "@0/1/CI high" = hi, "@1/0/Estimate" = log(2) / co(f, 2, 1), "@1/0/CI low" = log(2) / hi)
dc <- subset(as.data.frame(Indometh), Subject == 1, c(time, conc)); save(dc, "decay")
f <- nf(conc ~ c + s * exp(-k * time), dc, list(c = .1, s = 2, k = 1)); ref("c35_decay", r2 = r2(f, dc$conc), s = sigma(f), aicc = aicc(f), "@0/0/Estimate" = co(f, 2, 1), "@0/1/SE" = co(f, 3, 2), "@0/2/Estimate" = co(f, 1, 1), "@0/2/CI low" = co(f, 1, 1) - tq(f) * co(f, 1, 2))
save(cars, "cars")
f <- nf(dist ~ a * speed^b, cars, list(a = .5, b = 1.6)); ref("c35_power", r2 = r2(f, cars$dist), "@0/0/Estimate" = co(f, 1, 1), "@0/0/SE" = co(f, 1, 2), "@0/1/Estimate" = co(f, 2, 1))
f <- nf(dist ~ a * exp(k * speed), cars, list(a = 10, k = .1)); ref("c35_growth", s = sigma(f), "@0/0/SE" = co(f, 1, 2), "@0/1/Estimate" = co(f, 2, 1), "@1/0/Estimate" = log(2) / co(f, 2, 1))

# ---- growth: made up
h <- rep(0:16, each = 2); gr <- data.frame(Hours = h, OD600 = round(1.8 / (1 + exp(-.65 * (h - 7))) + .02 * z(34, .3), 4)); save(gr, "growth")
gl <- nf(OD600 ~ a / (1 + exp(-k * (Hours - m))), gr, list(a = 1.8, k = .6, m = 7)); gg <- nf(OD600 ~ a * exp(-exp(-k * (Hours - m))), gr, list(a = 2, k = .4, m = 6))
gv <- function(case, f, d, ...) ref(case, max = co(f, 1, 1), max_low = co(f, 1, 1) - tq(f) * co(f, 1, 2), k = co(f, 2, 1), mid = co(f, 3, 1), r2 = r2(f, d), s = sigma(f), aicc = aicc(f), "@0/1/SE" = co(f, 2, 2), "@0/2/SE" = co(f, 3, 2), ...)
K <- co(gl, 2, 1); gv("d47", gl, gr$OD600, mu = co(gl, 1, 1) * K / 4, lag = co(gl, 3, 1) - 2 / K, double = log(2) / K, "@2/1/AICc" = aicc(gg), "@2/1/Difference in AICc" = aicc(gg) - aicc(gl))
K <- co(gg, 2, 1); gv("d47_gompertz", gg, gr$OD600, mu = co(gg, 1, 1) * K / exp(1), lag = co(gg, 3, 1) - 1 / K)
ref("c35_best", aicc = aicc(gl), r2 = r2(gl, gr$OD600), "@0/0/Estimate" = co(gl, 1, 1))
or <- data.frame(Tree = as.integer(as.character(Orange$Tree)), age = Orange$age, circumference = Orange$circumference); save(or, "orange")
f <- nf(circumference ~ a / (1 + exp(-k * (age - m))), or, list(a = 190, k = 1 / 350, m = 720)); gv("d47_orange", f, or$circumference)

# ---- dose-response
data(ryegrass, package = "drc"); rg <- data.frame(Concentration = ryegrass$conc, "Root length" = ryegrass$rootl, check.names = FALSE); save(rg, "ryegrass")
p4 <- function(x, b, t, e, h) b + (t - b) / (1 + 10^((e - log10(x)) * h))
d <- data.frame(x = rg[[1]], y = rg[[2]])
dr <- function(case, f, hill, b, t, ...) { i <- which(names(coef(f)) == "e"); ref(case, ec50 = 10^co(f, i, 1), ci_low = 10^(co(f, i, 1) - tq(f) * co(f, i, 2)), ci_high = 10^(co(f, i, 1) + tq(f) * co(f, i, 2)), hill = hill, bottom = b, top = t, s = sigma(f), ...) }
f <- nf(y ~ p4(x, b, t, e, h), d, list(b = .5, t = 7.8, e = .5, h = -3)); dr("d39", f, co(f, 4, 1), co(f, 1, 1), co(f, 2, 1), r2 = r2(f, d$y), "@1/0/SE" = co(f, 1, 2), "@1/1/SE" = co(f, 2, 2), "@1/2/SE" = co(f, 3, 2), "@1/3/SE" = co(f, 4, 2))
f <- nf(y ~ p4(x, b, t, e, -1), d, list(b = .1, t = 8, e = .5)); dr("d39_3pl", f, -1, co(f, 1, 1), co(f, 2, 1))
x <- rep(c(.01, .03, .1, .3, 1, 3, 10, 30), each = 3)  # made up
cp <- data.frame(Compound = rep(c("Drug A", "Drug B"), each = 24), Dose = c(x, x), Response = round(c(p4(x, 0, 100, log10(.4), -1.1), p4(x, 0, 100, log10(2.5), -.9)) + 3 * z(48, .1), 2)); save(cp, "compounds")
fa <- nf(Response ~ p4(Dose, 0, 100, e, h), subset(cp, Compound == "Drug A"), list(e = -.4, h = -1)); fb <- nf(Response ~ p4(Dose, 0, 100, e, h), subset(cp, Compound == "Drug B"), list(e = .4, h = -1))
dr("d39_groups", fa, co(fa, 2, 1), 0, 100, "@0/1/Midpoint" = 10^co(fb, 1, 1), "@0/1/Hill slope" = co(fb, 2, 1), "@1/2/SE" = co(fb, 1, 2))

# ---- enzyme kinetics and binding
pu <- data.frame(Concentration = Puromycin$conc, Rate = Puromycin$rate, State = as.character(Puromycin$state)); save(pu, "puromycin"); p1 <- subset(pu, State == "untreated", c(Concentration, Rate)); save(p1, "puromycin1")
mm <- function(d) nf(Rate ~ V * Concentration / (K + Concentration), d, list(V = 200, K = .05)); ft <- mm(subset(pu, State == "treated")); fu <- mm(p1)
kv <- function(case, f, d, ...) ref(case, km = co(f, 2, 1), km_se = co(f, 2, 2), km_low = co(f, 2, 1) - tq(f) * co(f, 2, 2), vmax = co(f, 1, 1), vmax_se = co(f, 1, 2), vmax_high = co(f, 1, 1) + tq(f) * co(f, 1, 2), r2 = r2(f, d), s = sigma(f), ...)
kv("d40", fu, p1$Rate, "@0/0/Km" = co(ft, 2, 1), "@0/0/Vmax SE" = co(ft, 1, 2)); kv("d40_one", fu, p1$Rate)
ref("d42_specific", kd = co(fu, 2, 1), bmax = co(fu, 1, 1), kd_se = co(fu, 2, 2), "@0/0/Bmax" = co(ft, 1, 1))
g <- expand.grid(r = 1:2, Substrate = c(1, 2, 5, 10, 20, 50), Inhibitor = c(0, 5, 15)); iv <- data.frame(Substrate = g$Substrate, Inhibitor = g$Inhibitor, Rate = round(120 * g$Substrate / (6 * (1 + g$Inhibitor / 4) + g$Substrate * (1 + g$Inhibitor / 30)) + 1.2 * z(36, .7), 2)); save(iv, "inhibition")  # made up
sh <- list(V = 120, K = 6, I = 4)
fs <- list(Competitive = nf(Rate ~ V * Substrate / (K * (1 + Inhibitor / I) + Substrate), iv, sh), Uncompetitive = nf(Rate ~ V * Substrate / (K + Substrate * (1 + Inhibitor / I)), iv, list(V = 100, K = 8, I = 20)),
  Noncompetitive = nf(Rate ~ V * Substrate / ((K + Substrate) * (1 + Inhibitor / I)), iv, list(V = 110, K = 9, I = 15)), Mixed = nf(Rate ~ V * Substrate / (K * (1 + Inhibitor / I) + Substrate * (1 + Inhibitor / J)), iv, c(sh, J = 30)))
a <- sapply(fs, aicc)
for (n in names(fs)) { f <- fs[[n]]; ref(paste0("d41_", tolower(n)), ki = co(f, 3, 1), ki_se = co(f, 3, 2), ki_high = co(f, 3, 1) + tq(f) * co(f, 3, 2), km = co(f, 2, 1), vmax = co(f, 1, 1), ssr = deviance(f), aicc = aicc(f)) }
ref("d41", aicc = min(a), ki = co(fs[[which.min(a)]], 3, 1), "@1/1/Difference in AICc" = sort(a)[2] - min(a), "@1/2/AICc" = sort(a)[3], "@1/3/AICc" = sort(a)[4])
x <- rep(c(.5, 1, 2, 4, 8, 16, 32, 64), each = 2); bd <- data.frame(Ligand = x, Bound = round(850 * x / (5 + x) + 4 * x + 12 * z(16, .4), 1)); save(bd, "binding")  # made up
f <- nf(Bound ~ B * Ligand / (K + Ligand) + N * Ligand, bd, list(B = 850, K = 5, N = 4)); ref("d42", kd = co(f, 2, 1), kd_se = co(f, 2, 2), kd_high = co(f, 2, 1) + tq(f) * co(f, 2, 2), bmax = co(f, 1, 1), bmax_se = co(f, 1, 2), r2 = r2(f, bd$Bound), "@0/0/Nonspecific slope" = co(f, 3, 1))

# ---- ELISA: DNase standards (run 1) with made-up unknown samples
dn <- subset(as.data.frame(DNase), Run == 1); u <- c(.21, .23, .65, .67, 1.12, 1.09, 1.98, 2.6)
el <- data.frame(Sample = c(rep("Standard", 16), "S1", "S1", "S2", "S2", "S3", "S3", "S4", "S5"), Concentration = c(dn$conc, rep(NA, 8)), Absorbance = c(dn$density, u), Dilution = c(rep(1, 16), 1, 1, 10, 10, 10, 10, 1, 1)); save(el, "elisa")
sd4 <- data.frame(x = dn$conc, y = dn$density); f <- nf(y ~ p4(x, b, t, e, h), sd4, list(b = 0, t = 2.4, e = .65, h = 1)); cf <- coef(f)
inv <- function(y) uniroot(function(l) p4(10^l, cf[1], cf[2], cf[3], cf[4]) - y, c(-6, 6), tol = 1e-14)$root
ref("d43", r2 = r2(f, sd4$y), s = sigma(f), unknowns = 8, found = sum(u >= p4(min(dn$conc), cf[1], cf[2], cf[3], cf[4]) & u <= p4(max(dn$conc), cf[1], cf[2], cf[3], cf[4])), "@0/0/Estimate" = cf[1], "@0/1/Estimate" = cf[2], "@0/2/SE" = co(f, 3, 2), "@0/3/SE" = co(f, 4, 2), "@1/3/Read back" = 10^inv(mean(sd4$y[sd4$x == sort(unique(sd4$x))[4]])),
  "@2/0/Read from curve" = 10^inv(.21), "@2/2/Concentration" = 10 * 10^inv(.65), "@2/6/Concentration" = 10^inv(1.98), "@3/1/Mean concentration" = 5 * (10^inv(.65) + 10^inv(.67)), "@3/1/CV %" = 100 * sd(10^c(inv(.65), inv(.67))) / mean(10^c(inv(.65), inv(.67))))
f <- lm(y ~ x, sd4); ref("d43_linear", r2 = summary(f)$r.squared, s = sigma(f), "@0/0/SE" = co(f, 1, 2), "@0/1/Estimate" = co(f, 2, 1), "@2/4/Concentration" = (1.12 - coef(f)[1]) / coef(f)[2])

# ---- qPCR, bands, viability: made up
n <- 6; g <- rep(c("Control", "Drug low", "Drug high"), each = n); base <- .4 * z(18, .2)
qp <- data.frame(Sample = 1:18, Group = g, "Target Ct" = round(26.5 + base - rep(c(0, .9, 2.1), each = n) + .25 * z(18, .55), 2), "GAPDH Ct" = round(18.2 + base + .1 * z(18, .8), 2), "ACTB Ct" = round(19.6 + base + .12 * z(18, .35), 2), check.names = FALSE); save(qp, "qpcr")
vs <- function(y, g, lev) lapply(lev, function(l) t.test(y[g == l], y[g == "Control"]))
q <- function(case, y) { t <- vs(y, g, c("Drug high", "Drug low")); pv <- p.adjust(sapply(t, function(a) a$p.value), "holm"); i <- 1; dd <- -diff(t[[1]]$estimate)
  ref(case, ddct = dd, fold = 2^-dd, ci_low = 2^-t[[1]]$conf.int[2], ci_high = 2^-t[[1]]$conf.int[1], t = t[[1]]$statistic, df = t[[1]]$parameter, p = pv[1], "@0/1/Fold change" = 2^diff(t[[2]]$estimate), "@0/1/p" = t[[2]]$p.value, "@0/1/Adjusted p" = pv[2]) }
q("d44", qp[[3]] - (qp[[4]] + qp[[5]]) / 2); q("d44_efficiency", qp[[3]] * log2(1.95) - qp[[4]] * log2(2.02))
di <- expand.grid(r = 1:3, Amount = c(1, .1, .01, .001, .0001), Primer = c("Actin", "Gene X")); di <- data.frame(Primer = as.character(di$Primer), Amount = di$Amount, Ct = round(ifelse(di$Primer == "Actin", 16.2 - 3.34 * log10(di$Amount), 20.4 - 3.72 * log10(di$Amount)) + .09 * z(30, .15), 2)); save(di, "dilution")
fa <- lm(Ct ~ log10(Amount), subset(di, Primer == "Actin")); fb <- lm(Ct ~ log10(Amount), subset(di, Primer == "Gene X")); E <- function(b) 100 * (10^(-1 / b) - 1)
ref("d45", slope = coef(fa)[2], eff = E(coef(fa)[2]), ci_low = E(confint(fa)[2, 1]), ci_high = E(confint(fa)[2, 2]), r2 = summary(fa)$r.squared, "@0/1/Efficiency %" = E(coef(fb)[2]), "@0/1/Slope SE" = co(fb, 2, 2), "@0/1/Intercept" = coef(fb)[1])
x <- rep(c(0, .1, .3, 1, 3, 10, 30, 100), each = 4); mt <- data.frame(Dose = x, Absorbance = round(.08 + 1.1 * p4(x, .06, 1, log10(4), -1.2) + .035 * z(32, .45), 3)); save(mt, "mtt")
y <- 100 * (mt$Absorbance - .08) / (mean(mt$Absorbance[x == 0]) - .08); d <- data.frame(x, y)
f <- nf(y ~ p4(x, b, t, l + log10((t - 50) / (50 - b)) / h, h), d, list(b = 6, t = 100, l = .65, h = -1.2)); dl <- sort(unique(x))[-1]; tt <- lapply(dl, function(l) t.test(y[x == l], y[x == 0])); pv <- sapply(tt, function(a) a$p.value)
ref("d46", ic50 = 10^co(f, 3, 1), ci_low = 10^(co(f, 3, 1) - tq(f) * co(f, 3, 2)), ci_high = 10^(co(f, 3, 1) + tq(f) * co(f, 3, 2)), hill = co(f, 4, 1), s = sigma(f), k_sig = sum(p.adjust(pv, "holm") < .05), "@1/4/Mean" = mean(y[x == 3]), "@1/4/SD" = sd(y[x == 3]), "@2/4/p" = pv[5], "@2/4/Adjusted p" = p.adjust(pv, "holm")[5], "@2/3/CI low" = tt[[4]]$conf.int[1])
ba <- data.frame(Blot = rep(1:4, 3), Group = rep(c("Control", "siRNA", "Rescue"), each = 4), Target = round(c(rep(5200, 4), rep(1900, 4), rep(4600, 4)) * (1 + .1 * z(12, .25))), Actin = round(8000 * (1 + .06 * z(12, .6)))); save(ba, "bands")
y <- ba$Target / ba$Actin; y <- y / mean(y[1:4]); t <- vs(y, ba$Group, c("Rescue", "siRNA")); pv <- p.adjust(sapply(t, function(a) a$p.value), "holm")
ref("d49", fold = mean(y[5:8]), diff = mean(y[5:8]) - 1, ci_low = t[[2]]$conf.int[1], ci_high = t[[2]]$conf.int[2], t = t[[2]]$statistic, df = t[[2]]$parameter, p = pv[2], "@0/0/p" = t[[1]]$p.value, "@1/2/SD" = sd(y[5:8]))

# ---- field trials
oa <- data.frame(Block = as.character(oats$B), Variety = as.character(oats$V), Nitrogen = as.character(oats$N), Yield = oats$Y); save(oa, "oats")
s <- summary(aov(Yield ~ Variety * Nitrogen + Error(Block / Variety), oa)); a <- s[["Error: Block:Variety"]][[1]]; b <- s[["Error: Within"]][[1]]; bl <- s[["Error: Block"]][[1]]; gm <- mean(oa$Yield)
mb <- sort(tapply(oa$Yield, oa$Nitrogen, mean), decreasing = TRUE); se <- sqrt(2 * b[3, 3] / 18)
ref("d50", F = a[1, 4], p = a[1, 5], df2 = a[2, 1], cv = 100 * sqrt(a[2, 3]) / gm, F_sub = b[1, 4], p_sub = b[1, 5], F_int = b[2, 4], p_int = b[2, 5], cv_sub = 100 * sqrt(b[3, 3]) / gm, "@0/0/SS" = bl[1, 2], "@0/2/MS" = a[2, 3], "@0/5/MS" = b[3, 3], "@2/0/Least difference needed" = qt(.975, 10) * sqrt(2 * a[2, 3] / 24),
  "@4/0/p" = 2 * pt(-abs(mb[1] - mb[2]) / se, 45), "@4/0/Least difference needed" = qt(.975, 45) * se, "@6/0/W" = shapiro.test(resid(lm(Yield ~ Block * Variety + Variety * Nitrogen, oa)))$statistic)
rc <- subset(oa, Variety == "Golden.rain", c(Block, Nitrogen, Yield)); save(rc, "oats_rcbd")
v <- anova(lm(Yield ~ Block + Nitrogen, rc)); ms <- v[3, 3]; df <- v[3, 1]; mb <- sort(tapply(rc$Yield, rc$Nitrogen, mean), decreasing = TRUE); se <- sqrt(ms / 6)
common <- list(F = v[2, 4], p = v[2, 5], cv = 100 * sqrt(ms) / mean(rc$Yield), "@0/0/F" = v[1, 4], "@0/2/SS" = v[3, 2])
do.call(ref, c("d50_rcbd", common, list("@2/0/p" = 2 * pt(-abs(mb[1] - mb[2]) / (sqrt(2) * se), df), "@2/2/Least difference needed" = qt(.975, df) * sqrt(2) * se, "@3/0/W" = shapiro.test(resid(lm(Yield ~ Block + Nitrogen, rc)))$statistic)))
ref("d50_duncan", F = v[2, 4], "@2/0/Least difference needed" = qtukey(.95, 2, df) * se, "@2/2/Least difference needed" = qtukey(.95^3, 4, df) * se, "@2/1/p" = 1 - ptukey((mb[1] - mb[3]) / se, 3, df)^(1 / 2))
tk <- TukeyHSD(aov(Yield ~ Block + Nitrogen, rc), "Nitrogen")$Nitrogen
ref("d50_tukey", F = v[2, 4], "@2/0/Least difference needed" = qtukey(.95, 4, df) * se, "@2/2/p" = min(tk[, 4]), "@2/2/Difference" = max(abs(tk[, 1])))
