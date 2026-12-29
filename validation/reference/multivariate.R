# Independent reference values for multivariate, clustering and prediction analyses. Output: case <TAB> number <TAB> value.
options(digits = 17)
out <- character()
ref <- function(case, ...) { v <- list(...); for (k in names(v)) out <<- c(out, paste(case, k, format(as.numeric(v[[k]]), digits = 17), sep = "\t")) }
save <- function(d, name) write.csv(d, file.path("/tmp/data", paste0(name, ".csv")), row.names = FALSE, na = "")
dir.create("/tmp/data", showWarnings = FALSE)
library(MASS); library(cluster); library(class); library(glmnet); library(dbscan); library(randomForest)
us <- data.frame(State = rownames(USArrests), USArrests, Region = as.character(state.region)); save(us, "arrests")
I <- iris[, 1:4]; U <- USArrests; M <- mtcars
# The same repeatable shuffling as rda/multi.py: Park-Miller numbers, classes spread evenly over the folds.
fold <- function(y, k, seed) { n <- length(y); x <- (seed * 1000003 + 12345) %% 2147483647; key <- numeric(n); for (i in 1:n) { x <- (16807 * x) %% 2147483647; key[i] <- x }; f <- integer(n); f[order(as.integer(factor(y)), key)] <- (0:(n - 1)) %% k + 1; f }
pos <- function(V, w = 1) sweep(V, 2, ifelse(V[cbind(apply(abs(V * w), 2, which.max), 1:ncol(V))] < 0, -1, 1), "*")

en <- function(case, a, k, seed) { X <- as.matrix(M[, -1]); y <- M$mpg; n <- 32; s <- function(v) sqrt(mean((v - mean(v))^2)); top <- max(abs(crossprod(sweep(sweep(X, 2, colMeans(X)), 2, apply(X, 2, s), "/"), y - mean(y)))) / n / max(a, 1e-3)
  l <- top * 10^seq(0, -4, length.out = 100); g <- cv.glmnet(X, y, alpha = a, lambda = l, foldid = fold(rep(1, n), k, seed), thresh = 1e-20, maxit = 1e7, control = list(fdev = 0, devmax = 1)); b <- as.numeric(coef(g$glmnet.fit, s = g$lambda.min)); b1 <- as.numeric(coef(g$glmnet.fit, s = g$lambda.1se)); i <- g$index[1]
  ref(case, lambda = g$lambda.min, lambda_1se = g$lambda.1se, mse = g$cvm[i], se = g$cvsd[i], rmse = sqrt(g$cvm[i]), kept = sum(b[-1] != 0), kept_1se = sum(b1[-1] != 0), "@0/0/At the lowest error" = b[1], "@0/5/At the lowest error" = b[6], "@0/3/One-standard-error rule" = b1[4], "@0/9/At the lowest error" = b[10]) }
en("c38", 1, 10, 1); en("c38_ridge", 0, 10, 1); en("c38_elastic", .5, 5, 7)

p <- prcomp(I, scale. = TRUE); v <- p$sdev^2; R <- pos(p$rotation); S <- scale(I) %*% R
ref("f61", pc1 = 100 * v[1] / 4, pc12 = 100 * sum(v[1:2]) / 4, "@0/2/Eigenvalue" = v[3], "@1/0/PC1" = R[1, 1], "@1/1/PC2" = R[2, 2], "@1/3/PC4" = R[4, 4], "@2/2/PC1" = cor(I[, 3], S[, 1]), "@3/0/PC1" = S[1, 1], "@3/149/PC2" = S[150, 2])
p <- prcomp(U); v <- p$sdev^2; R <- pos(p$rotation); S <- scale(U, scale = FALSE) %*% R; ref("f61_raw", pc1 = 100 * v[1] / sum(v), pc2 = 100 * v[2] / sum(v), "@1/2/PC2" = R[3, 2], "@2/3/PC3" = cor(U[, 4], S[, 3]), "@3/9/PC1" = S[10, 1])

ld <- function(case, X, y) { y <- factor(y); m <- lda(X, y); n <- length(y); W <- sqrt(diag(Reduce(`+`, lapply(split(as.data.frame(X), y), function(d) cov(d) * (nrow(d) - 1))) / (n - nlevels(y)))); L <- pos(m$scaling, W); cv <- lda(X, y, CV = TRUE); w <- summary(manova(as.matrix(X) ~ y), test = "Wilks")$stats
  ref(case, wilks = w[1, 2], F = w[1, 3], df1 = w[1, 4], df2 = w[1, 5], p = w[1, 6], ld1 = 100 * m$svd[1]^2 / sum(m$svd^2), resub = 100 * mean(predict(m)$class == y), cv = 100 * mean(cv$class == y), "@2/0/LD1" = L[1, 1], "@2/2/LD1" = L[3, 1], "@0/1/Rows" = m$counts[2]); L }
L <- ld("f63", I, iris$Species); ref("f63", "@2/1/LD2" = L[2, 2], "@5/1/virginica" = table(iris$Species, lda(I, iris$Species, CV = TRUE)$class)[2, 3]); invisible(ld("f63_two", M[, c("mpg", "wt", "qsec")], M$am))

hc <- function(case, D, how, k, X, extra) { h <- hclust(D, how); z <- cutree(h, k); s <- silhouette(z, D); b <- max(table(z)); w <- names(which.max(table(z))); r <- length(h$height); ref(case, clusters = k, largest = b, sil = mean(s[, 3]), coph = cor(cophenetic(h), D), "@0/0/Silhouette" = mean(s[z == w, 3]), "@0/0/Mean Assault" = mean(U$Assault[z == w])); out <<- c(out, paste(case, sprintf("@3/%d/Height", r - 1), format(h$height[r], digits = 17), sep = "\t"), paste(case, "@3/10/Height", format(h$height[11], digits = 17), sep = "\t")) }
Z <- scale(U); best <- function(D, h) { v <- sapply(2:10, function(k) mean(silhouette(cutree(h, k), D)[, 3])); which.max(v) + 1 }
hc("f65", dist(Z), "ward.D2", 4); D <- dist(Z, "manhattan"); hc("f65_average", D, "average", best(D, hclust(D, "average"))); hc("f65_cor", as.dist(1 - cor(t(Z))), "complete", 3)

set.seed(1); X <- scale(I); D <- dist(X); k <- kmeans(X, 3, nstart = 200, iter.max = 100); s <- silhouette(k$cluster, D)[, 3]; w <- which.max(k$size)
ref("f66", within = k$tot.withinss, between = 100 * k$betweenss / k$totss, sil = mean(s), "@0/0/Samples" = k$size[w], "@0/0/Silhouette" = mean(s[k$cluster == w]), "@0/0/Mean Petal.Length" = mean(I[k$cluster == w, 3]), "@1/3/Variation within clusters" = kmeans(X, 4, nstart = 200, iter.max = 100)$tot.withinss)
D <- dist(Z); v <- sapply(2:10, function(k) mean(silhouette(kmeans(Z, k, nstart = 300, iter.max = 100)$cluster, D)[, 3])); K <- which.max(v) + 1; k <- kmeans(Z, K, nstart = 200); ref("f66_auto", clusters = K, sil = max(v), within = k$tot.withinss)
b <- dbscan::dbscan(X, eps = .6, minPts = 5); z <- b$cluster; i <- z > 0; ref("f66_dbscan", clusters = max(z), noise = sum(!i), sil = mean(silhouette(z[i], dist(X[i, ]))[, 3]), "@0/0/Samples" = max(table(z[i])), "@0/1/Samples" = sort(table(z[i]), decreasing = TRUE)[2])

# Forests involve chance: large ones from both programs must agree within the limits set in compare.py.
set.seed(1); f <- randomForest(I, iris$Species, ntree = 5000, importance = TRUE); im <- sort(100 * f$importance[, "MeanDecreaseAccuracy"], decreasing = TRUE); ref("f69", accuracy = 100 * mean(f$predicted == iris$Species), "@0/0/Loss of accuracy when shuffled, points" = im[1], "@0/1/Loss of accuracy when shuffled, points" = im[2])
f <- randomForest(M[, -1], M$mpg, ntree = 5000, importance = TRUE); im <- sort(f$importance[, 1], decreasing = TRUE); ref("f69_number", r2 = 100 * f$rsq[5000], rmse = sqrt(f$mse[5000]), "@1/0/Rise of squared error when shuffled" = im[1], "@1/1/Rise of squared error when shuffled" = im[2])

judge <- function(case, y, g) { y <- factor(y); g <- factor(g, levels(y)); t <- table(y, g); n <- sum(t); h <- diag(t); r <- rowSums(t); c <- colSums(t); pe <- sum(r * c) / n^2; se <- h / r; f1 <- 2 * h / (r + c); i <- outer(as.integer(y), seq_along(h), "==") * 1; j <- outer(as.integer(g), seq_along(h), "==") * 1; cv <- function(a, b) sum(sapply(seq_along(h), function(q) cov(a[, q], b[, q])))
  b <- binom.test(sum(h), n, max(r) / n, alternative = "greater"); ci <- binom.test(sum(h), n)$conf.int; ref(case, accuracy = 100 * sum(h) / n, acc_low = 100 * ci[1], acc_high = 100 * ci[2], kappa = irr::kappa2(cbind(as.character(y), as.character(g)))$value, balanced = 100 * mean(se), f1 = mean(f1), mcc = cv(i, j) / sqrt(cv(i, i) * cv(j, j)), p = b$p.value, base = 100 * max(r) / n, "@2/0/Specificity %" = 100 * (n - r[1] - c[1] + h[1]) / (n - r[1]), "@2/1/Precision %" = 100 * h[2] / c[2]) }
cv <- function(y, k, seed, f) { w <- fold(y, k, seed); g <- character(length(y)); for (i in 1:k) g[w == i] <- as.character(f(w != i, w == i)); g }
y <- iris$Species; judge("f71", y, cv(y, 5, 1, function(a, b) predict(lda(I[a, ], y[a]), I[b, ])$class))
judge("f71_knn", y, cv(y, 10, 3, function(a, b) { m <- colMeans(I[a, ]); s <- sapply(I[a, ], sd); knn(scale(I[a, ], m, s), scale(I[b, ], m, s), y[a], 7, use.all = FALSE) }))
data(aSAH, package = "pROC"); as <- data.frame(o = as.character(aSAH$outcome), S100b = aSAH$s100b, NDKA = aSAH$ndka, Age = aSAH$age, WFNS = as.integer(as.character(aSAH$wfns))); u <- as.integer(as$o == "Poor")
judge("f71_logistic", as$o, cv(as$o, 5, 1, function(a, b) ifelse(predict(glm(u[a] ~ ., binomial, as[a, -1]), as[b, -1]) > 0, "Poor", "Good")))
g <- replicate(15, mean(cv(as$o, 5, 1, function(a, b) predict(randomForest(as[a, -1], factor(as$o[a]), ntree = 300, mtry = 2), as[b, -1])) == as$o)); ref("f71_forest", accuracy = 100 * mean(g))
data(diagnoses, package = "irr"); judge("f71_given", as.character(diagnoses[[1]]), as.character(diagnoses[[2]]))
