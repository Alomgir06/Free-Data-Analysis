# Independent reference values for ordinal, multinomial and count regression. Output: case <TAB> number <TAB> value.
options(digits = 17)
out <- character()
ref <- function(case, ...) { v <- list(...); for (k in names(v)) out <<- c(out, paste(case, k, format(as.numeric(v[[k]]), digits = 17), sep = "\t")) }
save <- function(d, name) write.csv(d, file.path("/tmp/data", paste0(name, ".csv")), row.names = FALSE, na = "")
dir.create("/tmp/data", showWarnings = FALSE)
library(MASS); library(nnet)
h <- housing[rep(seq_len(nrow(housing)), housing$Freq), ]
h <- data.frame(Satisfaction = as.character(h$Sat), Influence = as.character(h$Infl), Type = as.character(h$Type), Contact = as.character(h$Cont)); save(h, "housing")
h$y <- factor(h$Satisfaction, levels = c("Low", "Medium", "High"), ordered = TRUE)
f <- polr(y ~ Influence + Type + Contact, h, Hess = TRUE, control = list(reltol = 1e-16, maxit = 1000)); f0 <- polr(y ~ 1, h); s <- summary(f)$coefficients
m <- multinom(factor(y, ordered = FALSE) ~ Influence + Type + Contact, h, trace = FALSE, reltol = 1e-16, abstol = 1e-12, maxit = 2000)
ll <- as.numeric(logLik(f)); l0 <- as.numeric(logLik(f0)); lm <- as.numeric(logLik(m)); g <- 2 * (lm - ll)
ref("c33", n = nrow(h), loglik = ll, chi2 = 2 * (ll - l0), df = 6, p = pchisq(2 * (ll - l0), 6, lower.tail = FALSE), r2 = 1 - ll / l0, aic = AIC(f), "@0/0/Coefficient" = s[1, 1], "@0/0/SE" = s[1, 2], "@0/3/Coefficient" = s[4, 1], "@0/5/z" = s[6, 3],
  "@0/5/p" = 2 * pnorm(-abs(s[6, 3])), "@0/1/Odds ratio" = exp(s[2, 1]), "@0/1/OR CI low" = exp(s[2, 1] - qnorm(.975) * s[2, 2]), "@1/0/Coefficient" = s[7, 1], "@1/1/SE" = s[8, 2], "@4/0/Chi-square" = g, "@4/0/df" = 6, "@4/0/p" = pchisq(g, 6, lower.tail = FALSE))
b <- coef(m); se <- summary(m)$standard.errors
ref("c33_multinomial", loglik = lm, chi2 = 2 * (lm - l0), df = 12, p = pchisq(2 * (lm - l0), 12, lower.tail = FALSE), r2 = 1 - lm / l0, aic = AIC(m), "@0/0/Coefficient" = b[1, 2], "@0/0/SE" = se[1, 2], "@0/6/Coefficient" = b[2, 2], "@0/11/SE" = se[2, 7],
  "@0/9/Odds ratio" = exp(b[2, 5]), "@0/9/OR CI high" = exp(b[2, 5] + qnorm(.975) * se[2, 5]), "@1/0/Coefficient" = b[1, 1], "@1/1/SE" = se[2, 1])

w <- data.frame(Breaks = warpbreaks$breaks, Wool = as.character(warpbreaks$wool), Tension = c(L = "low", M = "medium", H = "high")[as.character(warpbreaks$tension)]); save(w, "breaks")
ct <- glm.control(epsilon = 1e-14, maxit = 200)
rows <- function(case, f, f0, k, ...) { s <- summary(f)$coefficients; x <- 2 * as.numeric(logLik(f) - logLik(f0)); ref(case, loglik = logLik(f), chi2 = x, df = k, p = pchisq(x, k, lower.tail = FALSE), aic = AIC(f), "@0/0/Coefficient" = s[1, 1], "@0/0/SE" = s[1, 2], "@0/2/Coefficient" = s[3, 1], "@0/2/SE" = s[3, 2],
  "@0/2/p" = s[3, 4], "@0/2/Rate ratio" = exp(s[3, 1]), "@0/2/RR CI low" = exp(s[3, 1] - qnorm(.975) * s[3, 2]), "@0/2/RR CI high" = exp(s[3, 1] + qnorm(.975) * s[3, 2]), ...) }
po <- glm(Breaks ~ Wool + Tension, poisson, w, control = ct); disp <- sum(resid(po, "pearson")^2) / po$df.residual
rows("c34", po, glm(Breaks ~ 1, poisson, w, control = ct), 3, dispersion = disp, "@2/0/Pearson chi-square" = disp * po$df.residual)
cn <- glm.control(epsilon = 1e-10, maxit = 200); nb <- glm.nb(Breaks ~ Wool + Tension, w, control = cn); lr <- 2 * as.numeric(logLik(nb) - logLik(po))
rows("c34_negbin", nb, glm.nb(Breaks ~ 1, w, control = cn), 3, theta = nb$theta, "@2/0/Chi-square" = lr, "@2/0/p" = pchisq(lr, 1, lower.tail = FALSE) / 2)
i <- data.frame(District = as.integer(as.character(Insurance$District)), Group = as.character(Insurance$Group), Holders = Insurance$Holders, Claims = Insurance$Claims); save(i, "claims")
i$Group <- factor(i$Group, levels = sort(unique(i$Group), method = "radix"))
rows("c34_exposure", glm(Claims ~ District + Group + offset(log(Holders)), poisson, i, control = ct), glm(Claims ~ 1 + offset(log(Holders)), poisson, i, control = ct), 4)
