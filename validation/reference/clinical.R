# Independent reference values for clinical and agreement analyses. Output: case <TAB> number <TAB> value.
options(digits = 17)
out <- character()
ref <- function(case, ...) { v <- list(...); for (k in names(v)) out <<- c(out, paste(case, k, format(as.numeric(v[[k]]), digits = 17), sep = "\t")) }
save <- function(d, name) write.csv(d, file.path("/tmp/data", paste0(name, ".csv")), row.names = FALSE, na = "")
dir.create("/tmp/data", showWarnings = FALSE)
library(survival); library(irr); library(vcd); library(MASS)
lu <- data.frame(Days = lung$time, Status = ifelse(lung$status == 2, "dead", "censored"), Sex = ifelse(lung$sex == 1, "male", "female"), ECOG = lung$ph.ecog); save(lu, "lung")
S <- Surv(lu$Days, lu$Status == "dead")
f <- survfit(S ~ Sex, lu); m <- summary(f)$table; at <- summary(f, times = 365); d <- survdiff(S ~ Sex, lu); lp <- function(d) pchisq(d$chisq, length(d$n) - 1, lower.tail = FALSE)
ref("e51", n = 228, events = sum(S[, 2]), chi2 = d$chisq, df = 1, p = lp(d), "@0/0/Median" = m[1, "median"], "@0/0/CI low" = m[1, "0.95LCL"], "@0/0/CI high" = m[1, "0.95UCL"], "@0/1/Median" = m[2, "median"], "@0/1/CI high" = m[2, "0.95UCL"],
  "@1/0/Survival" = at$surv[1], "@1/0/At risk" = at$n.risk[1], "@1/1/CI low" = at$lower[2], "@1/1/CI high" = at$upper[2], "@2/0/Expected events" = d$exp[1])
f <- survfit(S ~ 1, conf.int = .9); m <- summary(f)$table; at <- summary(f, times = 100); ref("e51_one", median = m["median"], "@0/0/CI low" = m["0.9LCL"], "@0/0/CI high" = m["0.9UCL"], "@1/0/Survival" = at$surv, "@1/0/CI low" = at$lower, "@2/9/Survival" = f$surv[10], "@2/9/CI high" = f$upper[10])
# one patient has ECOG 3 and dies: kept, as survdiff does
d <- survdiff(S ~ ECOG, lu); ref("e51_three", chi2 = d$chisq, df = 3, p = lp(d), "@1/2/Expected events" = d$exp[3])

data(aSAH, package = "pROC"); as <- data.frame(Outcome = as.character(aSAH$outcome), S100b = aSAH$s100b, NDKA = aSAH$ndka, WFNS = as.integer(as.character(aSAH$wfns)), Age = aSAH$age); save(as, "asah")
library(pROC); q <- function(...) suppressMessages(roc(..., quiet = TRUE))
r1 <- q(as$Outcome, as$S100b, levels = c("Good", "Poor"), direction = "<"); r2 <- q(as$Outcome, as$NDKA, levels = c("Good", "Poor"), direction = "<"); ci <- ci.auc(r1); b <- coords(r1, "best", ret = c("threshold", "sensitivity", "specificity"), transpose = FALSE); rt <- roc.test(r1, r2, method = "delong"); se <- sqrt(var(r1))
ref("e53", auc = auc(r1), se = se, ci_low = ci[1], ci_high = ci[3], p = 2 * pnorm(-abs((auc(r1) - .5) / se)), cut = b$threshold[1], sens = 100 * b$sensitivity[1], spec = 100 * b$specificity[1], "@0/1/AUC" = auc(r2), "@0/1/SE" = sqrt(var(r2)), "@1/0/z" = rt$statistic, "@1/0/p" = rt$p.value)
r <- q(mtcars$am, mtcars$wt, levels = c(0, 1), direction = ">"); ci <- ci.auc(r); b <- coords(r, "best", ret = c("threshold", "sensitivity", "specificity"), transpose = FALSE); ref("e53_lower", auc = auc(r), ci_low = ci[1], ci_high = min(ci[3], 1), cut = b$threshold[1], sens = 100 * b$sensitivity[1], spec = 100 * b$specificity[1])

dg <- data.frame("S100b test" = ifelse(as$S100b > .205, "positive", "negative"), Outcome = as$Outcome, check.names = FALSE); save(dg, "diagnostic")
t <- table(dg[[1]] == "positive", dg$Outcome == "Poor"); tp <- t[2, 2]; fp <- t[2, 1]; fn <- t[1, 2]; tn <- t[1, 1]; bt <- function(k, n) binom.test(k, n)$conf.int * 100
s <- tp / (tp + fn); c0 <- tn / (tn + fp); L <- s / (1 - c0); sl <- sqrt(1 / tp - 1 / (tp + fn) + 1 / fp - 1 / (fp + tn))
ref("e54", sens = 100 * s, spec = 100 * c0, ppv = 100 * tp / (tp + fp), npv = 100 * tn / (tn + fn), sens_low = bt(tp, tp + fn)[1], sens_high = bt(tp, tp + fn)[2], spec_low = bt(tn, tn + fp)[1], accuracy = 100 * (tp + tn) / nrow(dg), "@1/2/CI low" = bt(tp, tp + fp)[1], "@1/3/CI high" = bt(tn, tn + fn)[2], "@2/0/Value" = L, "@2/0/CI low" = L * exp(-qnorm(.975) * sl), "@2/1/Value" = (1 - s) / c0)
ref("e54_prevalence", ppv = 100 * s * .05 / (s * .05 + (1 - c0) * .95), npv = 100 * c0 * .95 / (c0 * .95 + (1 - s) * .05))

bw <- data.frame(Smoker = ifelse(birthwt$smoke == 1, "yes", "no"), "Low weight" = ifelse(birthwt$low == 1, "yes", "no"), check.names = FALSE); save(bw, "birthweight")
y <- as.integer(bw[[2]] == "yes"); x <- as.integer(bw[[1]] == "yes"); ct <- glm.control(epsilon = 1e-14, maxit = 100); g <- glm(y ~ x, binomial, control = ct); l <- glm(y ~ x, binomial(log), control = ct, start = c(-1, .1)); i <- glm(y ~ x, binomial(identity), control = ct, start = c(.2, .1)); w <- function(f) confint.default(f)[2, ]
ch <- chisq.test(table(x, y), correct = FALSE)
ref("e55", or = exp(coef(g)[2]), or_low = exp(w(g)[1]), or_high = exp(w(g)[2]), rr = exp(coef(l)[2]), rr_low = exp(w(l)[1]), rr_high = exp(w(l)[2]), rd = 100 * coef(i)[2], rd_low = 100 * w(i)[1], rd_high = 100 * w(i)[2], chi2 = ch$statistic, p = ch$p.value, risk1 = 100 * mean(y[x == 1]), "@2/1/p" = fisher.test(table(x, y))$p.value, "@3/0/NNT or NNH" = 1 / coef(i)[2])

# Peak flow readings of 17 people, Bland and Altman, Lancet 1986
pf <- data.frame("Large meter" = c(494, 395, 516, 434, 476, 557, 413, 442, 650, 433, 417, 656, 267, 478, 178, 423, 427), "Mini meter" = c(512, 430, 520, 428, 500, 600, 364, 380, 658, 445, 432, 626, 260, 477, 259, 350, 451), check.names = FALSE); save(pf, "pefr")
d <- pf[[1]] - pf[[2]]; av <- rowMeans(pf); tt <- t.test(d); lf <- summary(lm(d ~ av))$coefficients; hl <- qt(.975, 16) * sd(d) * sqrt(1 / 17 + 1.96^2 / 32)
ref("e56", bias = mean(d), bias_low = tt$conf.int[1], bias_high = tt$conf.int[2], sd = sd(d), low = mean(d) - 1.96 * sd(d), high = mean(d) + 1.96 * sd(d), p = tt$p.value, slope = lf[2, 1], p_slope = lf[2, 4], "@0/1/CI low" = mean(d) - 1.96 * sd(d) - hl, "@2/0/W" = shapiro.test(d)$statistic)

# Ratings of 6 targets by 4 judges, Shrout and Fleiss 1979
rt <- matrix(c(9, 2, 5, 8, 6, 1, 3, 2, 8, 4, 6, 8, 7, 1, 2, 6, 10, 5, 6, 9, 6, 2, 4, 7), 6, byrow = TRUE); colnames(rt) <- paste("Judge", 1:4); save(as.data.frame(rt), "ratings")
ic <- function(m, t, u) icc(rt, m, t, u); o <- list(ic("oneway", "agreement", "single"), ic("twoway", "agreement", "single"), ic("twoway", "consistency", "single"), ic("oneway", "agreement", "average"), ic("twoway", "agreement", "average"), ic("twoway", "consistency", "average"))
v <- list(); for (j in 1:6) { v[[sprintf("@0/%d/ICC", j - 1)]] <- o[[j]]$value; v[[sprintf("@0/%d/CI low", j - 1)]] <- o[[j]]$lbound; v[[sprintf("@0/%d/CI high", j - 1)]] <- o[[j]]$ubound }
# irr puts the averaged ICC into the degrees of freedom of the ICC(2,k) interval. Shrout and Fleiss use the
# single-rater one and step the limits up; psych follows them, so that interval is taken from psych.
ps <- psych::ICC(rt, lmer = FALSE)$results; v[["@0/4/CI low"]] <- ps[5, "lower bound"]; v[["@0/4/CI high"]] <- ps[5, "upper bound"]
do.call(ref, c("e60", list(icc = o[[2]]$value, F = o[[2]]$Fvalue), v)); ref("e60_average", icc = o[[6]]$value, ci_low = o[[6]]$lbound, F = o[[6]]$Fvalue, p = o[[6]]$p.value)

data(diagnoses); data(anxiety); di <- as.data.frame(lapply(diagnoses, as.character)); names(di) <- paste("Rater", 1:6); save(di, "diagnoses"); save(anxiety, "anxiety")
k <- kappam.fleiss(di, detail = TRUE); ka <- kappam.fleiss(di, exact = FALSE); ag <- mean(apply(di, 1, function(r) (sum(table(r)^2) - 6) / 30))
ref("j127", kappa = ka$value, z = ka$statistic, p = ka$p.value, agree = 100 * ag, "@2/0/Rater 2" = 100 * mean(di[[1]] == di[[2]]))
ko <- function(case, a, b, w, vw) { t <- table(factor(a, sort(unique(c(a, b)))), factor(b, sort(unique(c(a, b))))); i <- kappa2(cbind(a, b), w); v <- Kappa(t, weights = vw)[[if (w == "unweighted") "Unweighted" else "Weighted"]]; ref(case, kappa = i$value, z = i$statistic, p = i$p.value, "@0/0/SE" = v[2], ci_low = v[1] - qnorm(.975) * v[2], ci_high = min(v[1] + qnorm(.975) * v[2], 1)) }
ko("j127_cohen", di[[1]], di[[2]], "unweighted", "Equal-Spacing"); ko("j127_linear", anxiety$rater1, anxiety$rater2, "equal", "Equal-Spacing"); ko("j127_quadratic", anxiety$rater1, anxiety$rater2, "squared", "Fleiss-Cohen")
# Krippendorff's own example: 4 coders, 12 units, with gaps
nm <- matrix(c(1, 1, NA, 1, 2, 2, 3, 2, 3, 3, 3, 3, 3, 3, 3, 3, 2, 2, 2, 2, 1, 2, 3, 4, 4, 4, 4, 4, 1, 1, 2, 1, 2, 2, 2, 2, NA, 5, 5, 5, NA, NA, 1, 1, NA, NA, 3, NA), 4); cd <- as.data.frame(t(nm)); names(cd) <- paste0("c", 1:4); save(cd, "coders")
for (s in c("nominal", "ordinal", "interval")) ref(paste0("j127_", s), kappa = kripp.alpha(nm, s)$value)
