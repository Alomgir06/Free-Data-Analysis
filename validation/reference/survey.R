# Independent reference values for questionnaire analyses. Output: case <TAB> number <TAB> value.
options(digits = 17)
out <- character()
ref <- function(case, ...) { v <- list(...); for (k in names(v)) out <<- c(out, paste(case, k, format(as.numeric(v[[k]]), digits = 17), sep = "\t")) }
save <- function(d, name) write.csv(d, file.path("/tmp/data", paste0(name, ".csv")), row.names = FALSE, na = "")
dir.create("/tmp/data", showWarnings = FALSE)
data(bfi, package = "psychTools"); it <- c(paste0("A", 1:5), paste0("C", 1:5), paste0("E", 1:5)); b <- bfi[, c(it, "gender")]; b <- b[complete.cases(b), ][1:300, ]
sv <- data.frame(b[, it], Gender = ifelse(b$gender == 1, "male", "female")); save(sv, "survey"); X <- sv[, it]; A <- X[, 1:5]
p <- 100 * prop.table(sapply(A, function(v) table(factor(v, 1:6))), 2); up <- colSums(p[4:6, ])
ref("h88", best_pct = max(up), worst_pct = min(up), "@0/0/1" = p[1, 1], "@0/3/6" = p[6, 4], "@1/1/Upper half %" = up[2], "@1/2/Lower half %" = 100 - up[3], "@1/2/Median (position)" = median(A[[3]]), "@1/4/Q1" = quantile(A[[5]], .25), "@1/4/Mean (position)" = mean(A[[5]]), "@1/0/SD" = sd(A[[1]]))
ctl <- list(opt = list(factr = 10, pgtol = 0, maxit = 2000))
al <- function(X) { C <- cov(X); k <- ncol(X); k / (k - 1) * (1 - sum(diag(C)) / sum(C)) }
re <- function(case, X, i) { n <- nrow(X); k <- ncol(X); a <- al(X); R <- cor(X); rb <- mean(R[lower.tri(R)]); f <- factanal(covmat = R, n.obs = n, factors = 1, control = ctl); s <- sapply(X, sd); l <- f$loadings[, 1] * s; o <- sum(l)^2 / (sum(l)^2 + sum(f$uniquenesses * s^2))
  ref(case, alpha = a, ci_low = 1 - (1 - a) * qf(.975, n - 1, (n - 1) * (k - 1)), ci_high = 1 - (1 - a) * qf(.025, n - 1, (n - 1) * (k - 1)), std = k * rb / (1 + (k - 1) * rb), omega = o, n = n)
  out <<- c(out, paste(case, sprintf("@1/%d/Correlation with the rest", i - 1), format(cor(X[[i]], rowSums(X[, -i])), digits = 17), sep = "\t"), paste(case, sprintf("@1/%d/Alpha if left out", i - 1), format(al(X[, -i]), digits = 17), sep = "\t"), paste(case, sprintf("@1/%d/Factor loading", i - 1), format(abs(f$loadings[i, 1]), digits = 17), sep = "\t")) }
Y <- X; for (v in c("A1", "C4", "C5", "E1", "E2")) Y[[v]] <- 7 - Y[[v]]
re("h89", Y[, 1:5], 3); re("h89_all", Y, 11)

R <- cor(X); n <- 300; k <- 15; Q <- -cov2cor(solve(R)); o <- !diag(k); kmo <- sum(R[o]^2) / (sum(R[o]^2) + sum(Q[o]^2)); ev <- eigen(R)$values; ba <- -(n - 1 - (2 * k + 5) / 6) * log(det(R))
top <- function(L) { L <- L[, order(-colSums(L^2)), drop = FALSE]; L %*% diag(ifelse(colSums(L) < 0, -1, 1), ncol(L)) }
f3 <- factanal(covmat = R, n.obs = n, factors = 3, rotation = "none", control = ctl); V <- varimax(unclass(f3$loadings), eps = 1e-15)$loadings; V <- unclass(V)
U <- lm.fit(V, V * abs(V)^3)$coefficients; U <- U %*% diag(sqrt(diag(solve(t(U) %*% U)))); P <- V %*% U; ph <- solve(t(U) %*% U); od <- order(-colSums(P^2)); sg <- ifelse(colSums(P[, od]) < 0, -1, 1); ph <- ph[od, od] * outer(sg, sg); P <- top(P)
ref("h91", kmo = kmo, bartlett = ba, bartlett_p = pchisq(ba, 105, lower.tail = FALSE), explained = 100 * sum(1 - f3$uniquenesses) / k, "@1/0/Factor 1" = P[1, 1], "@1/7/Factor 2" = P[8, 2], "@1/14/Factor 3" = P[15, 3], "@1/3/Uniqueness" = f3$uniquenesses[4], "@1/2/KMO" = sum(R[3, -3]^2) / (sum(R[3, -3]^2) + sum(Q[3, -3]^2)),
  "@2/0/Eigenvalue" = ev[1], "@3/0/Factor 2" = ph[1, 2], "@3/1/Factor 3" = ph[2, 3], "@4/0/Chi-square" = f3$STATISTIC, "@4/0/df" = f3$dof, "@4/0/p" = f3$PVAL)
m <- sum(ev > 1); f <- factanal(covmat = R, n.obs = n, factors = m, rotation = "none", control = ctl); W <- top(unclass(varimax(unclass(f$loadings), eps = 1e-15)$loadings))
ref("h91_varimax", m = m, explained = 100 * sum(1 - f$uniquenesses) / k, "@1/0/Factor 1" = W[1, 1], "@1/9/Factor 2" = W[10, 2], "@3/2/Sum of squared loadings" = sum(W[, 3]^2), "@4/0/Chi-square" = f$STATISTIC)
f <- factanal(covmat = cor(A), n.obs = n, factors = 1, rotation = "none", control = ctl); l <- top(unclass(f$loadings)); ref("h91_none", "@1/0/Factor 1" = l[1, 1], "@1/4/Factor 1" = l[5, 1], "@4/0/p" = f$PVAL)
f <- factanal(covmat = R, factors = 1, control = ctl); ref("h100", first = 100 * ev[1] / k, ml = 100 * sum(f$loadings^2) / k, over1 = m, "@1/4/Cumulative %" = 100 * sum(ev[1:5]) / k)

# made-up class test: 60 students, 8 questions
z <- function(n, s) qnorm(((1:n) * 0.6180339887 + s) %% 1 * 0.96 + 0.02); key <- strsplit("ACBDABCD", "")[[1]]; ab <- z(60, .3); hard <- c(-1.2, -.6, -.2, 0, .3, .6, 1, -.4); dis <- c(1, 1.2, .8, 1.1, .9, 1, .7, -.1)
qz <- data.frame(Student = 1:60); for (j in 1:8) { ok <- dis[j] * ab - hard[j] + .9 * z(60, .11 * j) > 0; w <- setdiff(LETTERS[1:4], key[j]); qz[[paste0("Q", j)]] <- ifelse(ok, key[j], w[(1:60 * 7 + j) %% 3 + 1]) }; save(qz, "quiz")
Z <- sapply(1:8, function(j) as.numeric(qz[[j + 1]] == key[j])); tt <- rowSums(Z); g <- 16; od <- order(tt); pq <- colMeans(Z)
ref("h90", mean = mean(tt), sd = sd(tt), mean_pct = 100 * mean(Z), kr20 = 8 / 7 * (1 - sum(pq * (1 - pq)) / mean((tt - mean(tt))^2)), "@0/2/Difficulty (share correct)" = pq[3], "@0/3/Discrimination (corrected r)" = cor(Z[, 4], tt - Z[, 4]), "@0/7/Discrimination (corrected r)" = cor(Z[, 8], tt - Z[, 8]),
  "@0/0/Top 27% minus bottom 27%" = mean(Z[od[45:60], 1]) - mean(Z[od[1:16], 1]), "@2/0/Chosen by %" = 100 * mean(qz$Q1 == "A"), "@2/0/Mean total of those who chose it" = mean(tt[qz$Q1 == "A"]))

mc <- transform(mtcars, h = hp - mean(hp), w = wt - mean(wt)); f <- lm(mpg ~ h * w, mc); s <- summary(f); a <- anova(lm(mpg ~ h + w, mc), f)
sl <- function(v) summary(lm(mpg ~ hp * I(wt - v), mtcars))$coefficients[2, ]; lo <- sl(mean(mtcars$wt) - sd(mtcars$wt)); hi <- sl(mean(mtcars$wt) + sd(mtcars$wt)); jn <- uniroot(function(v) abs(sl(v)[3]) - qt(.975, 28), c(3, 4.2), tol = 1e-13)$root
ref("h97", F = a$F[2], p = a$P[2], dr2 = s$r.squared - summary(lm(mpg ~ h + w, mc))$r.squared, r2 = s$r.squared, "@0/1/Coefficient" = s$coefficients[2, 1], "@0/3/SE" = s$coefficients[4, 2], "@1/0/Slope" = lo[1], "@1/0/SE" = lo[2], "@1/2/Slope" = hi[1], "@1/2/p" = hi[4], "@3/0/to" = jn)
f <- lm(Sepal.Length ~ Petal.Length * Species + Sepal.Width, iris); a <- anova(lm(Sepal.Length ~ Petal.Length + Species + Sepal.Width, iris), f); q <- function(l) summary(lm(Sepal.Length ~ Petal.Length * relevel(Species, l) + Sepal.Width, iris))$coefficients[2, ]
ref("h97_category", F = a$F[2], df1 = 2, df2 = f$df.residual, p = a$P[2], r2 = summary(f)$r.squared, "@1/0/Slope" = q("setosa")[1], "@1/1/SE" = q("versicolor")[2], "@1/2/p" = q("virginica")[4])
