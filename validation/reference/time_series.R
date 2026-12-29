# Independent reference values for the time-series analyses. Output: case <TAB> number <TAB> value.
options(digits = 17)
out <- character()
ref <- function(case, ...) { v <- list(...); for (k in names(v)) out <<- c(out, paste(case, k, format(as.numeric(v[[k]]), digits = 17), sep = "\t")) }
save <- function(d, name) write.csv(d, file.path("/tmp/data", paste0(name, ".csv")), row.names = FALSE, na = "")
dir.create("/tmp/data", showWarnings = FALSE)
library(vars); library(urca); library(tseries); library(forecast); library(ARDL)
ap <- AirPassengers; month <- sprintf("%d-%02d", floor(time(ap) + 1e-6), cycle(ap)); save(data.frame(Month = month, Passengers = as.numeric(ap)), "airpassengers")
data(Canada); ca <- as.data.frame(Canada); q <- sprintf("%d Q%d", floor(time(Canada) + 1e-6), cycle(Canada)); save(data.frame(Quarter = q, ca), "canada")
data(denmark, package = "urca"); dk <- denmark[, c("LRM", "LRY", "IBO", "IDE")]; save(data.frame(Quarter = sub(":0?", " Q", as.character(denmark$ENTRY)), dk), "denmark")

strong <- function(a, r) max(0, 1 - var(r) / var(a + r))
de <- function(case, t, s, r, mult, word) { ok <- !is.na(t); f <- if (mult) log else identity; pat <- tapply(as.numeric(s), as.numeric(cycle(ap)), mean); tt <- as.numeric(t)[ok]; v <- list(period = 12, first = tt[1], last = tail(tt, 1), ft = strong(f(tt), f(as.numeric(r)[ok])), fs = strong(f(as.numeric(s)[ok]), f(as.numeric(r)[ok])))
  v[[paste0("@0/6/", word, " (mean over the years)")]] <- pat[7]; v[["@1/70/Trend"]] <- t[71]; v[["@1/70/Seasonal"]] <- s[71]; v[["@1/70/Remainder"]] <- r[71]; v[["@1/143/Seasonally adjusted"]] <- if (mult) ap[144] / s[144] else ap[144] - s[144]; do.call(ref, c(case, v)) }
d <- decompose(ap, "multiplicative"); de("i103", d$trend, d$seasonal, d$random, TRUE, "Factor")
d <- decompose(ap); de("i103_additive", d$trend, d$seasonal, d$random, FALSE, "Effect")
# R's compiled stl() gives wrong values at the start of a series when built with flang 22 (see the R NEWS entry on stl()), as here.
# So its published source is followed step by step in plain R code instead.
est <- function(y, len, deg, xs, a, b) { n <- length(y); j <- a:b; h <- max(xs - a, b - xs); if (len > n) h <- h + (len - n) %/% 2; r <- abs(j - xs); w <- ifelse(r <= .999 * h, ifelse(r <= .001 * h, 1, (1 - (r / h)^3)^3), 0); w <- w / sum(w)
  if (deg > 0) { m <- sum(w * j); v <- sum(w * (j - m)^2); if (sqrt(v) > .001 * (n - 1)) w <- w * ((xs - m) / v * (j - m) + 1) }; sum(w * y[j]) }
ess <- function(y, len, deg) { n <- length(y); a <- 1; b <- min(len, n); o <- numeric(n); for (i in 1:n) { if (len < n && i > (len + 1) %/% 2 && b != n) { a <- a + 1; b <- b + 1 }; o[i] <- est(y, len, deg, i, a, b) }; o }
ma <- function(x, k) sapply(1:(length(x) - k + 1), function(i) mean(x[i:(i + k - 1)]))
plain <- function(y, p, ns, nt, nl) { n <- length(y); tr <- numeric(n); for (it in 1:2) { z <- y - tr; cy <- numeric(n + 2 * p); for (j in 1:p) { v <- z[seq(j, n, p)]; k <- length(v); cy[seq(j, n + 2 * p, p)] <- c(est(v, ns, 0, 0, 1, min(ns, k)), ess(v, ns, 0), est(v, ns, 0, k + 1, max(1, k - ns + 1), k)) }; se <- cy[p + 1:n] - ess(ma(ma(ma(cy, p), p), 3), nl, 1); tr <- ess(y - se, nt, 1) }; ts(cbind(se, tr, y - se - tr), frequency = p) }
d <- plain(as.numeric(ap), 12, 13, 21, 13); de("i103_stl", d[, 2], d[, 1], d[, 3], FALSE, "Effect")

adf <- function(x, type, k) ur.df(x, type = type, lags = k)@teststat[1]; kp <- function(x, type) ur.kpss(x, type = type, lags = "short")@teststat
e <- ca$e; quiet <- suppressWarnings
ref("i104", adf = adf(e, "drift", 2), kpss = kp(e, "mu"), kpss_p = quiet(kpss.test(e, "Level")$p.value), "@0/1/ADF" = adf(diff(e), "drift", 2), "@0/1/KPSS" = kp(diff(e), "mu"), "@0/2/ADF" = adf(ca$prod, "drift", 2))
ref("i104_trend", adf = adf(ca$rw, "trend", 1), kpss = kp(ca$rw, "tau"), kpss_p = quiet(kpss.test(ca$rw, "Trend")$p.value))
U <- ca$U; m <- ceiling(12 * (84 / 100)^.25); dU <- diff(U); aic <- sapply(0:m, function(k) { i <- (m + 1):83; X <- cbind(1, U[i], if (k) sapply(1:k, function(j) dU[i - j])); AIC(lm(dU[i] ~ X - 1)) }); k <- which.min(aic) - 1; ref("i104_auto", adf = if (k) adf(U, "drift", k) else summary(lm(dU ~ U[-84]))$coef[2, 3], adf_lags = k)
ref("i104_p", adf_p = punitroot(adf(e, "drift", 2), N = Inf, trend = "c", statistic = "t"), "@0/2/ADF p" = punitroot(adf(ca$prod, "drift", 2), N = Inf, trend = "c", statistic = "t"))

# Restarted from its own answer with small steps, so that the optimum is as exact as R allows.
fine <- function(...) { a <- list(..., method = "ML"); f <- do.call(arima, a)
  for (i in 1:4) { o <- list(reltol = 1e-15, maxit = 1000, ndeps = rep(1e-4, length(coef(f)))); f <- tryCatch(do.call(arima, c(a, list(init = coef(f), optim.control = o))), error = function(e) { cat("restart stopped\n"); f }) }
  f }
ari <- function(case, x, o, s, h, m = 1, xreg = NULL, new = NULL, back = identity) { f <- fine(x, o, list(order = s, period = m), xreg = xreg, include.mean = is.null(xreg) && o[2] + s[2] == 0); w <- x; if (s[2]) w <- diff(w, m); if (o[2]) w <- diff(w)
  g <- fine(as.numeric(w), c(o[1], 0, o[3]), list(order = c(s[1], 0, s[3]), period = m), include.mean = !is.null(xreg) || o[2] + s[2] == 0); k <- length(g$coef) + 1; L <- min(if (m > 1) 2 * m else 10, length(w) %/% 5); free <- sum(o[-2], s[-2]); L <- max(L, free + 3); b <- Box.test(residuals(g), L, "Ljung", fitdf = free)
  p <- predict(f, h, newxreg = new); z <- qnorm(.975); ref(case, loglik = g$loglik, aic = AIC(g), bic = -2 * g$loglik + k * log(length(w)), sigma2 = g$sigma2)
  ref(case, "next" = back(p$pred[1]), next_low = back(p$pred[1] - z * p$se[1]), next_high = back(p$pred[1] + z * p$se[1]), end = back(p$pred[h]), end_low = back(p$pred[h] - z * p$se[h]), end_high = back(p$pred[h] + z * p$se[h]), lb = b$statistic, lb_df = b$parameter, lb_p = b$p.value); g }
g <- ari("i105", log(ap), c(0, 1, 1), c(0, 1, 1), 24, 12, back = exp); ref("i105", "@1/0/Estimate" = g$coef[1], "@1/1/Estimate" = g$coef[2]); ref("i105_se", "@1/0/SE" = sqrt(g$var.coef[1, 1]), "@1/1/SE" = sqrt(g$var.coef[2, 2]))
g <- ari("i105_mean", ca$U, c(2, 0, 1), c(0, 0, 0), 8); ref("i105_mean", "@1/0/Estimate" = g$coef[4], "@1/1/Estimate" = g$coef[1], "@1/3/Estimate" = g$coef[3]); ref("i105_mean_se", "@1/0/SE" = sqrt(g$var.coef[4, 4]), "@1/2/SE" = sqrt(g$var.coef[2, 2]))
g <- ari("i105_drift", ca$rw, c(1, 1, 0), c(0, 0, 0), 6, xreg = 1:84, new = 85:90); ref("i105_drift", "@1/0/Estimate" = g$coef[2], "@1/1/Estimate" = g$coef[1])
f <- auto.arima(ap, lambda = 0, stepwise = FALSE, approximation = FALSE); cat("auto:", arimaorder(f), "\n"); ref("i105_auto", loglik = f$loglik, aic = f$aic)

gc1 <- function(M, p, to, from) { Z <- embed(as.matrix(M), p + 1); K <- ncol(M); X <- Z[, -(1:K)]; y <- Z[, to]; drop <- from + K * (0:(p - 1)); a <- lm(y ~ X); b <- lm(y ~ X[, -drop]); F <- (deviance(b) - deviance(a)) / p / (deviance(a) / a$df.residual); c(F, pf(F, p, K * a$df.residual, lower.tail = FALSE)) }
V <- ca[, c("prod", "e", "U")]; v <- VAR(V, p = 2, type = "const"); I <- irf(v, n.ahead = 10, ortho = TRUE, boot = FALSE)$irf; fe <- fevd(v, n.ahead = 10); a <- gc1(V, 2, 1, 2); b <- gc1(V, 2, 3, 2)
# Standard errors of the impulse responses by the delta method, with numerical derivatives.
K <- 3; Tn <- 82; A <- t(sapply(v$varresult, coef)); S <- summary(v)$covres; Z <- cbind(v$datamat[, -(1:3)]); Z <- as.matrix(Z); CA <- kronecker(S, solve(crossprod(Z)))
vh <- which(lower.tri(S, TRUE)); D <- matrix(0, 9, 6); for (j in 1:6) { E <- matrix(0, 3, 3); E[vh[j]] <- 1; E <- pmax(E, t(E)); D[, j] <- E }; Dp <- solve(crossprod(D), t(D)); CS <- 2 * Dp %*% kronecker(S, S) %*% t(Dp) / Tn
resp <- function(th, h) { A <- t(matrix(th[1:21], 7)); Sg <- matrix(D %*% th[22:27], 3); P <- list(diag(3)); for (i in 1:h) P[[i + 1]] <- A[, 1:3] %*% P[[i]] + (if (i > 1) A[, 4:6] %*% P[[i - 1]] else 0); as.numeric(P[[h + 1]] %*% t(chol(Sg))) }
th <- c(t(A), S[vh]); se <- function(h) { J <- sapply(1:27, function(i) { d <- 1e-5 * max(abs(th[i]), 1e-2); u <- l <- th; u[i] <- u[i] + d; l[i] <- l[i] - d; (resp(u, h) - resp(l, h)) / 2 / d }); matrix(sqrt(diag(J[, 1:21] %*% CA %*% t(J[, 1:21]) + J[, 22:27] %*% CS %*% t(J[, 22:27]))), 3) }
ref("i106", root = max(roots(v)), lags = 2, n = 82, "@0/0/F" = a[1], "@0/0/p" = a[2], "@0/5/F" = b[1], "@0/5/p" = b[2], "@2/1/Coefficient" = A[1, 1], "@2/1/SE" = coef(v)$prod[1, 2], "@2/1/p" = coef(v)$prod[1, 4], "@3/0/Response" = I$prod[1, 1], "@3/14/Response" = I$prod[4, 2], "@3/98/Response" = I$U[11, 3], "@4/2/Shock to e" = 100 * fe$U[10, 2], "@4/0/Shock to U" = 100 * fe$prod[10, 3])
ref("i106_se", "@3/3/SE" = se(3)[1, 1], "@3/14/SE" = se(3)[2, 1], "@3/98/SE" = se(10)[3, 3])
W <- as.data.frame(apply(ca[, c("e", "U")], 2, diff)); s <- VARselect(W, 8, "const"); p <- s$selection[1]; v <- VAR(W, p = p, type = "const"); a <- causality(v, cause = "U")$Granger; b <- causality(v, cause = "e")$Granger; ref("i106_auto", lags = p, root = max(roots(v)), "@0/0/F" = a$statistic, "@0/0/p" = a$p.value, "@0/1/F" = b$statistic, "@0/1/p" = b$p.value)

j <- ca.jo(dk, type = "trace", ecdet = "none", K = 2, spec = "transitory"); w <- ca.jo(dk, type = "eigen", ecdet = "none", K = 2, spec = "transitory"); ref("i107", trace = rev(j@teststat)[1], n = 53, "@0/0/Eigenvalue" = j@lambda[1], "@0/2/Statistic" = rev(j@teststat)[3], "@1/0/Statistic" = rev(w@teststat)[1], "@1/3/Statistic" = rev(w@teststat)[4], "@2/1/Weight" = j@V[2, 1] / j@V[1, 1], "@2/3/Weight" = j@V[4, 1] / j@V[1, 1])
# Published limits: MacKinnon, Haug and Michelis (1999), four series; Pesaran, Shin and Smith (2001), case III, three regressors.
ref("i107_limits", "@0/0/5% limit" = 47.85613, "@0/1/5% limit" = 29.79707, "@0/2/5% limit" = 15.49471, "@0/3/5% limit" = 3.841466, "@1/0/5% limit" = 27.58434)
ref("i107_ardl_limits", low = 3.23, high = 4.35)
bound <- function(case, o) { m <- ardl(LRM ~ LRY + IBO + IDE, data = ts(dk), order = o); u <- uecm(m); b <- bounds_f_test(u, case = 3); l <- multipliers(m); s <- summary(u)$coefficients; i <- match("LRY", l$Term); ref(case, F = b$statistic, speed = s["L(LRM, 1)", 1], n = nobs(m), "@2/0/SE" = l[i, 3], "@2/2/p" = l[match("IDE", l$Term), 5]); out <<- c(out, paste(case, "@2/0/Long-run effect on LRM", format(l$Estimate[i], digits = 17), sep = "\t")) }
bound("i107_ardl", c(2, 2, 2, 2))
Y <- as.matrix(dk); g <- expand.grid(1:4, 1:4, 1:4, 1:4); i <- 5:55; aic <- apply(g, 1, function(o) { X <- cbind(1, sapply(1:o[1], function(l) Y[i - l, 1]), do.call(cbind, lapply(2:4, function(j) sapply(0:o[j], function(l) Y[i - l, j])))); 51 * log(mean(lm.fit(X, Y[i, 1])$residuals^2)) + 2 * ncol(X) }); o <- as.integer(g[which.min(aic), ]); cat("ardl:", o, "\n"); bound("i107_auto", o)

ve <- function(case, X, r, K, extra) { j <- ca.jo(X, type = "trace", ecdet = "none", K = K, spec = "transitory"); f <- cajorls(j, r = r); N <- nrow(j@R0); k <- ncol(X); s <- summary(f$rlm); df <- f$rlm$df.residual; sc <- sqrt(df / N); a <- t(coef(f$rlm)[1:r, , drop = FALSE]); sg <- crossprod(resid(f$rlm)) / N
  se <- matrix(nrow = k - r, byrow = TRUE, sqrt(diag(kronecker(solve(t(a) %*% solve(sg) %*% a), solve(crossprod(j@RK[, (r + 1):k])))))); s1 <- s[[1]]$coefficients; s2 <- s[[2]]$coefficients; z <- s1[1, 1] / (s1[1, 2] * sc); v <- list(speed = s1[1, 1], p = 2 * pnorm(-abs(z)), n = N); v[[sprintf("@0/%d/Weight", k - 1)]] <- f$beta[k, 1]; v[[sprintf("@0/%d/SE", k - 1)]] <- se[k - r, 1]; v[[sprintf("@0/%d/SE", r)]] <- se[1, 1]
  v[["@1/1/Adjustment"]] <- s2[1, 1]; v[["@1/1/SE"]] <- s2[1, 2] * sc; v[["@2/0/Coefficient"]] <- s1["constant", 1]; v[["@2/0/SE"]] <- s1["constant", 2] * sc; v[["@2/1/Coefficient"]] <- s1[r + 2, 1]; v[["@2/1/SE"]] <- s1[r + 2, 2] * sc; do.call(ref, c(case, v)) }
ve("i108", dk, 1, 2); ve("i108_two", ca[, c("prod", "e", "U", "rw")], 2, 3)
