# Independent reference values for the text and network analyses. Output: case <TAB> number <TAB> value.
options(digits = 17)
out <- character()
ref <- function(case, ...) { v <- list(...); for (k in names(v)) out <<- c(out, paste(case, k, format(as.numeric(v[[k]]), digits = 17), sep = "\t")) }
save <- function(d, name) write.csv(d, file.path("/tmp/data", paste0(name, ".csv")), row.names = FALSE, na = "")
dir.create("/tmp/data", showWarnings = FALSE)
library(tm); library(ca); library(igraph)
# Made-up example data; every value is written once here.
online <- c(
"I could watch the recorded lecture again at night, so I finally understood the statistics part. The internet was slow on some days, but the recordings saved me.",
"The online class saved me two hours of travel every day. I used that time to read, and my grades went up.",
"My connection dropped during almost every live session. The teacher could not wait for me, and I missed many examples.",
"I felt alone in front of the screen. Nobody asked questions, and the teacher did not know who was lost.",
"Recorded lectures are the best thing about this course. I stop the video, write my notes, and continue when I am ready.",
"It was hard to stay focused at home. My phone was always near me, and the family needed help during the live session.",
"The schedule was flexible, which matters because I work in the evening. Without online classes I would have left the university.",
"Our teacher answered every question in the chat, even the simple ones. I asked more questions online than I ever did in a room.",
"The internet package was expensive. I paid for extra data every week only to join the live session.",
"I liked the short quizzes after each video. They showed me quickly what I had not understood.",
"Group work online was difficult. Two members never turned on their camera, and we finished the report without them.",
"The videos were too long. Forty minutes of slides without a break made me tired, and I skipped the end.",
"I live far from the city, and the online course was my only chance. The recordings and the flexible schedule made it possible.",
"The teacher uploaded the slides before the live session, so I could prepare. That small thing helped me a lot.",
"When the electricity failed, I lost the live session and also the quiz. There should be a second chance for problems like this.",
"I missed the laboratory. Watching a video of an experiment is not the same as holding the pipette.",
"At first I hated the screen, but the recorded lecture changed my mind. I watched the difficult parts three times.",
"Good course, but the feedback came late. I waited two weeks to learn whether my homework was right.",
"The internet connection in my village is weak. I joined the live session by phone and heard only half of it.",
"I watched every recorded lecture twice before the exam. The recordings were the reason I passed.",
"My internet connection failed during the exam, and nobody could tell me what to do.",
"In the live session the teacher asked a question and waited, but all cameras were off and all microphones were silent.",
"The recorded lecture is good for difficult parts, but I had nobody to discuss them with.",
"I could work in the morning and watch the videos at night. The flexible schedule kept me in the course.",
"The screen gave me a headache after three hours. A shorter live session would be better.",
"I shared one phone with my sister, so I missed the live session when she had her own class.",
"The videos had clear examples. When something was difficult, I watched the video again and wrote notes.",
"Because of the recordings I did not fear the exam. I could repeat each recorded lecture as often as I liked.",
"The internet package ended before the month did, and I lost the last week of videos.",
"Online I was not shy. I wrote my question in the chat, and the teacher answered it for everybody.")
room <- c(
"The teacher saw from our faces when we were lost and explained the idea again. That never happens on a screen.",
"I learned most from my friends in the classroom. We solved the problems together and discussed them after the class.",
"The room was crowded and hot. From the last row I could not read the board or hear the teacher.",
"Working in the laboratory gave me confidence. I made mistakes, the teacher corrected my hands, and the next experiment worked.",
"The bus takes ninety minutes. I arrived tired, and on some mornings I missed the beginning of the class.",
"I like the discussion in the classroom. When somebody asks a question, everybody hears the answer.",
"The teacher speaks too fast, and I am too shy to ask. After the class there is nobody to help me.",
"Group work was the best part. We sat around one table, shared the tasks, and presented our results to the class.",
"I need the classroom because it gives my day a structure. At home I would never open the book.",
"The class started at eight, which is too early for students who travel. Half of the seats were empty.",
"Our teacher used real examples from the hospital. We discussed one patient in every class, and I remember all of them.",
"The practical sessions were excellent, but there were only four microscopes for thirty students.",
"I made friends in this course. We still study together, and that support is worth the long travel.",
"Too much copying from the board. I wrote for an hour and understood nothing until I read the book at home.",
"The teacher knew our names. When I failed the first test, she talked with me after the class and made a plan.",
"There was no way to repeat a lecture that I had missed because of illness. A recording would help.",
"The discussion was lively, although the same five students always talked. The teacher should ask the others too.",
"Laboratory work and the discussion with my group helped me to connect the theory with practice.",
"The teacher asked questions in every class, so I had to prepare. That made me study each evening.",
"In the laboratory the teacher asked us to explain each step. I still remember the experiment.",
"The discussion after the experiment was the best part of the class. We compared our results with the other group.",
"The board was hard to read from the back, and the room was noisy during the group work.",
"I asked my friends when I did not understand the teacher. In the classroom help is always near.",
"The teacher asked shy students by name, but kindly. After some weeks I joined the discussion too.",
"Laboratory work needs more time. Our group had one hour, and the experiment was never finished.",
"I travel two hours to the classroom, but the discussion with my friends is worth the travel.",
"The room had forty students and two fans. In summer it was hard to follow the class after noon.",
"The teacher drew the idea on the board and asked us to complete it. I understood it at once.",
"When the bus was late, I missed the class and had to copy the notes of my friends.",
"Working together in the laboratory made us friends. We solved problems as a group and laughed at our mistakes.")
co <- data.frame(ID = 1:60, Course = rep(c("Online", "Classroom"), each = 30), Comment = c(online, room)); save(co, "comments")
bn <- data.frame(id = 1:8, x = c("অনলাইন ক্লাসে সময় বাঁচে, কিন্তু ইন্টারনেট খুব ধীর।", "শিক্ষক প্রশ্নের উত্তর দিয়েছেন। ক্লাসটি ভালো লেগেছে।", "ইন্টারনেট না থাকলে ক্লাস করা যায় না।", "রেকর্ড করা ক্লাস আবার দেখা যায়, এটা ভালো।", "শিক্ষক খুব ভালো, তবে সময় কম ছিল।", "ক্লাসে প্রশ্ন করতে লজ্জা লাগে।", "ইন্টারনেট প্যাকেজের দাম বেশি। শিক্ষক তা বোঝেন।", "ভালো ক্লাস, ভালো শিক্ষক, ধীর ইন্টারনেট।")); names(bn) <- c("ক্রম", "মন্তব্য"); save(bn, "comments_bangla")
set.seed(125); cd <- c("Cost", "Waiting time", "Staff attitude", "Distance", "Trust", "Information", "Privacy"); who <- rep(1:24, times = sample(3:6, 24, TRUE)); role <- ifelse(who <= 12, "Patient", "Nurse"); site <- c("Clinic A", "Clinic B", "Clinic C")[(who - 1) %% 3 + 1]
pk <- function(r) { w <- if (r == "Patient") c(8, 6, 3, 4, 2, 2, 1) else c(1.2, 5, 3, 1, 3, 5, 2); paste(sort(sample(cd, sample(1:3, 1), prob = w)), collapse = "; ") }
cs <- data.frame(Passage = seq_along(who), Participant = sprintf("P%02d", who), Role = role, Site = site, Codes = vapply(role, pk, "")); save(cs, "codes")
save(as.data.frame(margin.table(HairEyeColor, c(1, 2))), "hair_eye")
data(smoke); save(data.frame(Staff = c("Senior managers", "Junior managers", "Senior employees", "Junior employees", "Secretaries"), as.data.frame(unclass(smoke))), "smoke")
ka <- make_graph("Zachary"); el <- as_edgelist(ka); save(data.frame(From = paste0("M", el[, 1]), To = paste0("M", el[, 2])), "karate")
set.seed(129); pn <- c("Amina", "Badal", "Chitra", "Dipu", "Eva", "Farid", "Gita", "Habib", "Ira", "Jamal", "Kona", "Liton", "Mita", "Nayan", "Oishi", "Polash"); g1 <- rep(1:2, each = 8); ad <- do.call(rbind, lapply(1:16, function(i) { j <- sample(setdiff(1:16, i), sample(2:4, 1), prob = ifelse(g1[-i] == g1[i], 6, 1) * ifelse((1:16)[-i] %in% c(3, 12), 3, 1)); data.frame(Asks = pn[i], Asked = pn[j], Times = sample(1:5, length(j), TRUE)) })); save(ad, "advice")

W <- function(x) regmatches(x, gregexpr("[\\p{L}\\p{M}\\p{N}]+(?:'[\\p{L}\\p{M}\\p{N}]+)*", x, perl = TRUE))
w <- lapply(W(tolower(co$Comment)), function(v) v[!grepl("^[0-9]+$", v)]); A <- unlist(w); en <- stopwords::stopwords("en", "snowball")
top <- function(tb) { tb <- tb[order(-tb, names(tb), method = "radix")]; tb }
k <- top(table(A[!A %in% en])); f <- names(k)[1]; ref("j119", words = length(A), types = length(unique(A)), counted = sum(k), different = length(k), first_n = k[1], first_docs = sum(sapply(w, function(v) f %in% v)), first_rate = 1000 * k[1] / length(A), share = 100 * sum(k[1:20]) / sum(k), "@0/1/Count" = k[2], "@0/4/% of texts" = 100 * mean(sapply(w, function(v) names(k)[5] %in% v)), "@0/9/Per 1,000 words" = 1000 * k[10] / length(A))
b2 <- lapply(w, function(v) paste(head(v, -1), v[-1])[!head(v, -1) %in% c("i", "the") & !v[-1] %in% c("i", "the")]); k <- top(table(unlist(b2))); ref("j119_phrases", counted = sum(k), different = length(k), first_n = k[1], first_docs = sum(sapply(b2, function(v) names(k)[1] %in% v)), "@0/1/Count" = k[2], "@0/6/Count" = k[7])
v <- W(bn[[2]]); k <- top(table(unlist(v))); ref("j119_bangla", words = length(unlist(v)), types = length(k), first_n = k[1], first_docs = sum(sapply(v, function(z) names(k)[1] %in% z)), "@0/1/Count" = k[2], "@0/3/Count" = k[4])

g2 <- function(o) { e <- outer(rowSums(o), colSums(o)) / sum(o); s <- 2 * sum(ifelse(o > 0, o * log(o / e), 0)); c(sign(o[1, 1] - e[1, 1]) * s, e[1, 1]) }
kw <- function(case, hit, len, span, least, stop) { IN <- OUT <- character(); H <- 0; D <- 0
  for (v in w) { p <- which(hit(v)); H <- H + length(p); D <- D + (length(p) > 0); self <- unique(c(outer(p, 0:(len - 1), "+"))); cl <- if (length(p)) unique(c(outer(p, (-span):(len - 1 + span), "+"))) else integer(); i <- seq_along(v); IN <- c(IN, v[i %in% cl & !i %in% self]); OUT <- c(OUT, v[!i %in% cl & !i %in% self]) }
  u <- sort(unique(IN[!IN %in% stop])); u <- u[sapply(u, function(x) sum(IN == x)) >= least]; R <- t(sapply(u, function(x) { a <- sum(IN == x); b <- sum(OUT == x); g <- g2(rbind(c(a, length(IN) - a), c(b, length(OUT) - b))); c(a, g[2], a + b, g[1], pchisq(abs(g[1]), 1, lower.tail = FALSE), log2(a / g[2]), (a - g[2]) / sqrt(a)) })); R <- cbind(R, p.adjust(R[, 5], "BH")); R <- R[order(-R[, 4], rownames(R), method = "radix"), , drop = FALSE]
  L <- list(hits = H, inside = D, rate = 1000 * H / length(A)); for (r in unique(c(1, min(2, nrow(R)), nrow(R)))) for (j in 1:8) L[[paste0("@1/", r - 1, "/", c("Together", "Expected", "In all texts", "G²", "p", "MI", "t", "Adjusted p")[j])]] <- R[r, j]; do.call(ref, c(list(case), L)) }
kw("j120", function(v) grepl("^session", v), 1, 5, 2, en); kw("j120_phrase", function(v) c(head(v, -1) == "the" & v[-1] == "class", FALSE), 2, 3, 2, character())

no <- lapply(w, function(v) v[!v %in% en]); G <- split(no, co$Course); G <- lapply(G[c("Classroom", "Online")], unlist); al <- sort(unique(A[!A %in% en])); M <- sapply(G, function(v) table(factor(v, al)))
wt <- function(M) as.matrix(weightTfIdf(as.TermDocumentMatrix(slam::as.simple_triplet_matrix(M), weighting = weightTf))) * log(2)
Z <- wt(M); keep <- rowSums(M) >= 3; z1 <- sort(Z[keep, "Classroom"], decreasing = TRUE); z2 <- sort(Z[keep, "Online"], decreasing = TRUE); sm <- colSums(M)
KY <- t(apply(M[keep, ], 1, function(x) { g <- g2(rbind(c(x[2], sm[2] - x[2]), c(x[1], sm[1] - x[1])))[1]; c(x[2], x[1], g, pchisq(abs(g), 1, lower.tail = FALSE), log2(max(x[2], .5) / sm[2]) - log2(max(x[1], .5) / sm[1])) })); KY <- cbind(KY, p.adjust(KY[, 4], "BH")); KY <- KY[order(-KY[, 3], rownames(KY), method = "radix"), ]; n <- nrow(KY)
ref("j121", na = sm[2], nb = sm[1], tested = n, keys = sum(KY[, 6] < .05 & KY[, 3] > 0), anti = sum(KY[, 6] < .05 & KY[, 3] < 0), best_v = max(z1, z2), "@1/0/TF-IDF" = z1[1], "@1/3/TF-IDF" = z1[4], "@0/0/G² (minus: used less)" = KY[1, 3], "@0/0/p" = KY[1, 4], "@0/0/Adjusted p" = KY[1, 6], "@0/0/Log ratio" = KY[1, 5], "@0/1/Count in Online" = KY[2, 1], "@0/1/Per 1,000 in the rest" = 1000 * KY[2, 2] / sm[1], "@0/8/G² (minus: used less)" = KY[9, 3], "@0/8/Log ratio" = KY[9, 5], "@0/16/G² (minus: used less)" = KY[17, 3], "@0/16/Adjusted p" = KY[17, 6])
z0 <- min(10, sum(z1 > 0)); do.call(ref, c(list("j121"), setNames(list(z2[1], z2[3]), paste0("@1/", z0 + c(0, 2), "/TF-IDF"))))
al <- sort(unique(A)); M <- sapply(w, function(v) table(factor(v, al))); colnames(M) <- 1:60; Z <- wt(M); ref("j121_rows", best_v = max(Z), units = 60, "@0/0/TF-IDF" = max(Z[, 1]), "@0/4/TF-IDF" = sort(Z[, 1], decreasing = TRUE)[5], "@0/295/TF-IDF" = max(Z[, 60]))

S <- function(x) sapply(regmatches(x, gregexpr("[.!?]+(\\s|$)", x)), length)
mt <- function(v) { one <- function(v) { f <- 0; i <- 1; while (i <= length(v)) { r <- cumsum(!duplicated(v[i:length(v)])) / seq_along(i:length(v)); h <- which(r < .72)[1]; if (is.na(h)) { f <- f + (1 - tail(r, 1)) / .28; break }; f <- f + 1; i <- i + h }; length(v) / f }; (one(v) + one(rev(v))) / 2 }
ma <- function(v, k) mean(sapply(1:(length(v) - k + 1), function(i) length(unique(v[i:(i + k - 1)])) / k))
sy <- function(x) sapply(x, function(z) { z <- gsub("[^a-z]", "", z); kn <- c(people = 2, business = 2, every = 2, everyone = 3, everything = 3, evening = 2, laboratory = 4); if (z %in% names(kn)) return(kn[[z]]); if (nchar(z) <= 2) return(1); z <- sub("^y", "", z); z <- gsub("(?<=[a-z]{2}[^aeiouyl])e(?=(ly|ments?|ness|less|ful|fully)$)|(?<=^som)e(?=[a-z]{3})", "", z, perl = TRUE)
  if (grepl("(([^aeiouycgsxzhl]|[^cs]h|[aeiouy]l)es|([^aeiouydtl]|[aeiouyl]l|[aeiouy])ed|([^aeiouyl]|[aeiouyl]l)e)$", z)) z <- sub("e[sd]?$", "", z); cn <- function(p) sum(gregexpr(p, z, perl = TRUE)[[1]] > 0); max(1, cn("[aeiouy]+") + cn("ia(?!l$|n$|ge|lly$)|io(?!n|us)|iu|(?<![tcsg])ia([ln]$|lly$)|(?<![tcsxg])ious|[^qg]ua(?!r)|eo(?!u|n$)|[aeiouy]ing|([^tc]|sc)ien|iet|creat[eio]|(id|ar)eas?$|ism$")) })
di <- function(v, s, k) { n <- length(v); y <- sy(v); L <- sum(nchar(gsub("'", "", v))) / n; h <- mean(y >= 3); tb <- table(v); c(ttr = length(tb) / n, guiraud = length(tb) / sqrt(n), yule = 1e4 * (sum(tb^2) - n) / n^2, mattr = if (n >= k) ma(v, k) else NA, mtld = mt(v), syllables = mean(y), fre = 206.835 - 1.015 * n / s - 84.6 * mean(y), fk = .39 * n / s + 11.8 * mean(y) - 15.59, fog = .4 * (n / s + 100 * h), smog = 1.043 * sqrt(sum(y >= 3) * 30 / s) + 3.1291, ari = 4.71 * L + .5 * n / s - 21.43, cli = .0588 * 100 * L - .296 * 100 * s / n - 15.8) }
s <- S(co$Comment); a <- di(A, sum(s), 50); cl <- co$Course == "Classroom"; b <- di(unlist(w[cl]), sum(s[cl]), 50); d <- di(w[[5]], s[5], 20); a2 <- di(A, sum(s), 20)
do.call(ref, c(list("j124", words = length(A), sentences = sum(s), types = length(unique(A))), as.list(a), list("@0/0/MTLD" = b[["mtld"]], "@0/0/MATTR" = b[["mattr"]], "@0/0/Yule K" = b[["yule"]], "@1/0/Flesch reading ease" = b[["fre"]], "@1/0/SMOG" = b[["smog"]], "@1/0/Coleman-Liau" = b[["cli"]])))
ref("j124_rows", mattr = a2[["mattr"]], mtld = a2[["mtld"]], "@0/4/TTR" = d[["ttr"]], "@0/4/MATTR" = d[["mattr"]], "@0/4/MTLD" = d[["mtld"]], "@1/4/Gunning fog" = d[["fog"]], "@1/4/Flesch-Kincaid grade" = d[["fk"]], "@1/4/ARI" = d[["ari"]])

cc <- strsplit(cs$Codes, "; "); all <- unlist(cc); k <- top(table(all)); o <- names(k); un <- function(id) t(sapply(split(cc, id), function(z) o %in% unlist(z)))
X <- un(cs$Participant); colnames(X) <- o; Y <- crossprod(X); gr <- tapply(cs$Role, cs$Participant, function(z) z[1]); pv <- sapply(o, function(z) if (all(X[, z])) 1 else fisher.test(table(factor(X[, z], c(FALSE, TRUE)), gr))$p.value); ap <- p.adjust(pv, "BH"); up <- sort(Y[upper.tri(Y)], decreasing = TRUE)
ref("j125", units = 24, given = length(all), kinds = length(o), first_n = k[1], first_units = sum(X[, 1]), first_pct = 100 * mean(X[, 1]), pair_n = up[1], top_p = min(ap), "@0/2/Times given" = k[3], "@0/2/% of all codes" = 100 * k[3] / length(all), "@0/6/% of documents or persons" = 100 * mean(X[, 7]), "@1/3/Together in documents or persons" = up[4], "@2/0/p" = pv[1], "@2/1/p" = pv[2], "@2/2/Adjusted p" = ap[3], "@2/2/Patient %" = 100 * mean(X[gr == "Patient", 3]))
X <- un(cs$Passage); X <- X[order(as.integer(rownames(X))), ]; colnames(X) <- o; Y <- crossprod(X); pv <- sapply(o, function(z) suppressWarnings(chisq.test(table(X[, z], cs$Site), correct = FALSE))$p.value); up <- sort(Y[upper.tri(Y)], decreasing = TRUE); ref("j125_rows", units = nrow(cs), first_units = sum(X[, 1]), pair_n = up[1], top_p = min(p.adjust(pv, "BH")), "@2/0/p" = pv[1], "@2/4/p" = pv[5], "@2/6/Clinic B %" = 100 * mean(X[cs$Site == "Clinic B", 7]))

cor <- function(case, N, ro, cl) { f <- ca(N); q <- suppressWarnings(chisq.test(N, correct = FALSE)); ev <- f$sv^2; P <- sweep(f$rowcoord, 2, f$sv, "*"); C <- sweep(f$colcoord, 2, f$sv, "*"); sg <- apply(P, 2, function(x) sign(x[which.max(abs(x))])); P <- sweep(P, 2, sg, "*"); C <- sweep(C, 2, sg, "*"); s <- summary(f)
  L <- list(chi2 = q$statistic, df = q$parameter, p = q$p.value, n = sum(N), inertia = sum(ev), dim1 = 100 * ev[1] / sum(ev), dim2 = 100 * ev[2] / sum(ev), "@0/0/Eigenvalue" = ev[1], "@0/2/Eigenvalue" = ev[3]); for (h in 0:1) { L[[paste0("@2/", h, "/Axis 1")]] <- P[rownames(N)[ro][h + 1], 1]; L[[paste0("@2/", h, "/Axis 2")]] <- P[rownames(N)[ro][h + 1], 2]; L[[paste0("@3/", h, "/Axis 1")]] <- C[colnames(N)[cl][h + 1], 1]; L[[paste0("@3/", h, "/Axis 2")]] <- C[colnames(N)[cl][h + 1], 2] }
  i <- ro[1]; j <- cl[2]; L[["@2/0/Mass"]] <- f$rowmass[i]; L[["@2/0/Share of inertia %"]] <- 100 * f$rowinertia[i] / sum(ev); L[["@2/0/Contribution to axis 1 %"]] <- 100 * f$rowmass[i] * f$rowcoord[i, 1]^2; L[["@3/1/Contribution to axis 2 %"]] <- 100 * f$colmass[j] * f$colcoord[j, 2]^2; L[["@3/1/Quality on axis 1 (cos²)"]] <- C[j, 1]^2 / f$coldist[j]^2; do.call(ref, c(list(case), L)) }
H <- unclass(margin.table(HairEyeColor, c(1, 2))); H <- matrix(H, 4, dimnames = list(rownames(H), colnames(H))); cor("j128", H, order(rownames(H), method = "radix"), order(colnames(H), method = "radix")); cor("j128_table", as.matrix(smoke), 1:5, 1:4)

g <- simplify(ka); dg <- degree(g); bt <- betweenness(g, normalized = TRUE); cl <- closeness(g, normalized = TRUE); ei <- eigen_centrality(g)$vector; pr <- page_rank(g)$vector; tr <- transitivity(g, "local", isolates = "zero"); cm <- cluster_fast_greedy(g); o <- order(-dg, -bt)
ref("j129", nodes = vcount(g), edges = ecount(g), density = edge_density(g), mean_k = mean(dg), transitivity = transitivity(g), clustering = mean(tr), path = mean_distance(g), diameter = diameter(g), first_k = max(dg), bridge_v = max(bt), q = modularity(cm), groups = length(cm), parts = 1, "@0/0/Closeness" = cl[o[1]], "@0/2/Betweenness" = bt[o[3]], "@0/2/Eigenvector centrality" = ei[o[3]], "@0/2/PageRank" = pr[o[3]], "@0/4/Clustering" = tr[o[5]], "@0/4/Closeness" = cl[o[5]], "@1/0/Members" = max(sizes(cm)))
g <- graph_from_data_frame(ad[, 1:2]); E(g)$weight <- ad$Times; dg <- degree(g); bt <- betweenness(g, normalized = TRUE, weights = NA); cl <- closeness(g, mode = "out", normalized = TRUE, weights = NA); pr <- page_rank(g)$vector; u <- as_undirected(g, "collapse", edge.attr.comb = "sum"); tr <- transitivity(u, "localundirected", isolates = "zero", weights = NA); o <- order(-dg, -bt, names(dg), method = "radix"); cm <- cluster_fast_greedy(u); st <- strength(g)
ref("j129_directed", nodes = vcount(g), edges = ecount(g), density = edge_density(g), recip = 100 * reciprocity(g), transitivity = transitivity(u, "globalundirected"), path = mean_distance(g, weights = NA), diameter = diameter(g, weights = NA), first_k = max(dg), bridge_v = max(bt), q = modularity(cm), groups = length(cm), "@0/0/Incoming" = degree(g, mode = "in")[o[1]], "@0/0/Strength" = st[o[1]], "@0/1/Betweenness" = bt[o[2]], "@0/1/Closeness" = cl[o[2]], "@0/1/PageRank" = pr[o[2]], "@0/2/Clustering" = tr[o[3]], "@0/6/Closeness" = cl[o[7]], "@0/9/PageRank" = pr[o[10]])
