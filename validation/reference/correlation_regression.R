# Independent reference values for correlation and regression. Output: case <TAB> number <TAB> value.
options(digits = 17)
out <- character()
ref <- function(case, ...) { v <- list(...); for (k in names(v)) out <<- c(out, paste(case, k, format(as.numeric(v[[k]]), digits = 17), sep = "\t")) }
save <- function(d, name) write.csv(d, file.path("/tmp/data", paste0(name, ".csv")), row.names = FALSE, na = "")
dir.create("/tmp/data", showWarnings = FALSE)
r9 <- data.frame(x = c(2.1, 3.4, 1.2, 5.6, 4.4, 7.8, 6.1, 9.3, 8.2), y = c(1.9, 2.2, 3.1, 4.8, 2.9, 6.6, 7.4, 6.9, 5.1)); save(r9, "ranks9")
r24 <- data.frame(x = round(10 + 5 * sin((1:24) * 1.3) + (1:24) / 10, 4), y = round(20 + 4 * sin((1:24) * 1.3 + 1) + (1:24) / 7, 4)); stopifnot(!anyDuplicated(r24$x), !anyDuplicated(r24$y)); save(r24, "ranks24")
m <- mtcars; aq <- airquality

p <- function(case, a, b, conf = .95) { t <- cor.test(a, b, conf.level = conf); ref(case, r = t$estimate, t = t$statistic, df = t$parameter, p = t$p.value, ci_low = t$conf.int[1], ci_high = t$conf.int[2]) }
p("c25", m$wt, m$mpg); p("c25_missing", aq$Ozone, aq$Wind, .9)
k <- function(case, a, b, ...) { t <- suppressWarnings(cor.test(a, b, ...)); ref(case, r = t$estimate, p = t$p.value) }
k("c26_rho_ties", m$hp, m$mpg, method = "spearman", exact = FALSE); k("c26_rho_exact", r9$x, r9$y, method = "spearman", exact = TRUE); k("c26_rho_t", r24$x, r24$y, method = "spearman", exact = FALSE)
k("c26_tau_ties", m$hp, m$mpg, method = "kendall"); k("c26_tau_exact", r24$x, r24$y, method = "kendall", exact = TRUE)
# partial correlation through the regression t test: r = t / sqrt(t^2 + df)
pc <- function(case, f) { s <- summary(f); t <- s$coefficients[2, 3]; ref(case, r = t / sqrt(t^2 + f$df.residual), t = t, df = f$df.residual, p = s$coefficients[2, 4]) }
pc("c27", lm(mpg ~ hp + wt, m)); pc("c27_two", lm(Temp ~ Ozone + Wind + Solar.R, aq))
v <- c("mpg", "disp", "hp", "drat", "wt", "qsec"); pr <- combn(v, 2); pv <- apply(pr, 2, function(q) cor.test(m[[q[1]]], m[[q[2]]])$p.value); pa <- p.adjust(pv, "holm")
ref("c28", k_sig = sum(pa < .05), top_r = cor(m$disp, m$wt), "@0/1/hp" = cor(m$disp, m$hp), "@1/0/p" = pv[1], "@1/0/Adjusted p" = pa[1], "@1/4/Adjusted p" = pa[5], "@1/14/Adjusted p" = pa[15])
a4 <- na.omit(aq[, 1:4]); pr <- combn(names(a4), 2); pv <- apply(pr, 2, function(q) suppressWarnings(cor.test(a4[[q[1]]], a4[[q[2]]], method = "spearman", exact = FALSE))$p.value); pa <- p.adjust(pv, "BH")
ref("c28_rho", n = nrow(a4), k_sig = sum(pa < .05), "@0/0/Temp" = cor(a4$Ozone, a4$Temp, method = "spearman"), "@1/3/p" = pv[4], "@1/3/Adjusted p" = pa[4], "@1/5/Adjusted p" = pa[6])
li <- function(case, f) { s <- summary(f); ci <- confint(f); w <- shapiro.test(resid(f)); ref(case, intercept = coef(f)[1], slope = coef(f)[2], se = s$coefficients[2, 2], t = s$coefficients[2, 3], p = s$coefficients[2, 4], ci_low = ci[2, 1], ci_high = ci[2, 2], r2 = s$r.squared, F = s$fstatistic[1], s = s$sigma, "@2/0/W" = w$statistic, "@2/0/p" = w$p.value) }
li("c29", lm(mpg ~ wt, m)); li("c29_missing", lm(Ozone ~ Temp, aq))
vif1 <- function(f, j) { X <- model.matrix(f); 1 / (1 - summary(lm(X[, j] ~ X[, -c(1, j)]))$r.squared) }
mu <- function(case, f, sdx, js) { s <- summary(f); ci <- confint(f); fs <- s$fstatistic; ref(case, F = fs[1], df1 = fs[2], df2 = fs[3], p = pf(fs[1], fs[2], fs[3], lower.tail = FALSE), r2 = s$r.squared, r2_adj = s$adj.r.squared, vif_max = max(sapply(js, function(j) vif1(f, j))),
  "@0/1/Coefficient" = coef(f)[2], "@0/2/SE" = s$coefficients[3, 2], "@0/3/p" = s$coefficients[4, 4], "@0/2/CI low" = ci[3, 1], "@0/0/CI high" = ci[1, 2], "@0/1/VIF" = vif1(f, 2), "@0/1/Standardised" = coef(f)[2] * sdx) }
mu("c30", lm(mpg ~ wt + hp + qsec, m), sd(m$wt) / sd(m$mpg), 2:4); mu("c30_category", lm(Sepal.Length ~ Petal.Length + Species + Sepal.Width, iris), sd(iris$Petal.Length) / sd(iris$Sepal.Length), c(2, 5))
h <- function(case, f1, f2) { a <- anova(f1, f2); ref(case, r2_1 = summary(f1)$r.squared, r2_2 = summary(f2)$r.squared, F = a$F[2], df1 = a$Df[2], df2 = a$Res.Df[2], p = a$P[2], "@1/1/p" = summary(f1)$coefficients[2, 4], "@2/2/Coefficient" = coef(f2)[3]) }
h("c31", lm(mpg ~ wt, m), lm(mpg ~ wt + hp + qsec, m)); h("c31_category", lm(Sepal.Length ~ Petal.Length, iris), lm(Sepal.Length ~ Petal.Length + Species, iris))
lg <- function(case, f) { s <- summary(f)$coefficients; ci <- exp(confint.default(f)); x <- f$null.deviance - f$deviance; d <- f$df.null - f$df.residual; w <- suppressWarnings(wilcox.test(round(fitted(f), 12)[f$y == 1], round(fitted(f), 12)[f$y == 0], exact = FALSE))$statistic
  ref(case, chi2 = x, df = d, p = pchisq(x, d, lower.tail = FALSE), r2 = 1 - f$deviance / f$null.deviance, aic = AIC(f), loglik = logLik(f), auc = w / (sum(f$y == 1) * sum(f$y == 0)), "@0/0/Coefficient" = s[1, 1], "@0/0/SE" = s[1, 2], "@0/1/Coefficient" = s[2, 1], "@0/1/SE" = s[2, 2], "@0/1/p" = s[2, 4], "@0/1/Odds ratio" = exp(coef(f)[2]), "@0/1/OR CI low" = ci[2, 1], "@0/1/OR CI high" = ci[2, 2]) }
ct <- glm.control(epsilon = 1e-15, maxit = 100)
lg("c32", glm(am ~ wt, binomial, m, control = ct))
tg <- ToothGrowth; tg$dose <- factor(paste0("d", tg$dose)); lg("c32_category", glm(I(supp == "VC") ~ len + dose, binomial, tg, control = ct))
