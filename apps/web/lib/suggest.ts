import { byId, PLANNED } from "./registry";
import type { Column, Entry, Params } from "./types";

export type Pick = { id: string; why: string; params: Params };
export type Advice = { text: string; picks: Pick[] };

const has = (q: string, words: string[]) => words.some((w) => (/^[a-z]/i.test(w) ? new RegExp(`(^|[^a-z])${w}`, "i") : new RegExp(w)).test(q));
/** Row numbers and names: every value is different, so they are neither measurements nor groups. */
const isId = (c: Column) => c.levels === c.n && c.n > 2 && (c.kind === "category" || (c.integer && /(^|[^a-z])(id|no|nr|number|serial|sl|index|subject|sample|patient)([^a-z]|$)/i.test(c.name)));
const LATER: [string[], string][] = [
  [["cox", "hazard ratio"], "cox"], [["confirmatory factor", "cfa"], "confirmatory"], [["pls-?da"], "pls-da"], [["t-?sne", "umap"], "t-sne"], [["permanova"], "permanova"], [["svm", "support vector", "gradient boost", "xgboost"], "svm"], [["deseq", "rna-?seq", "differential expression"], "deseq2"], [["rmsf"], "rmsf"], [["hydrogen bond"], "hydrogen"], [["topic model"], "topic model"], [["sentiment"], "sentiment"], [["bibliometr"], "bibliometric"], [["thematic"], "thematic"],
];

/** Suggestions from fixed rules, made in the browser. Used when AI is off, and nothing is sent anywhere. */
export function suggest(question: string, columns: Column[]): Advice {
  const q = question.toLowerCase();
  const named = (c: Column) => (c.name.length > 1 && q.includes(c.name.toLowerCase()) ? 0 : 1);
  const usable = columns.filter((c) => !isId(c) && c.levels > 1).sort((a, b) => named(a) - named(b));
  const groups = usable.filter((c) => (c.kind === "category" && c.levels <= 20) || (c.integer && c.levels <= 6));
  const nums = usable.filter((c) => c.kind === "numeric" && !(c.integer && c.levels <= 6));
  const values = nums.length ? nums : usable.filter((c) => c.kind === "numeric");
  const y = values[0], g = groups.find((c) => c !== y), two = groups.filter((c) => c !== y).slice(0, 2);
  const picks: Pick[] = [];
  const add = (id: string, why: string, params: Params = {}) => { if (byId(id) && !picks.some((p) => p.id === id)) picks.push({ id, why, params }); };
  const yg: Params = y && g ? { value: y.name, group: g.name } : {};
  const checks = () => { add("a03_normality", "Checks whether the values look normally distributed, which helps you choose between the tests above.", y ? { value: y.name, ...(g ? { group: g.name } : {}) } : {}); };
  const paired = has(q, ["paired", "before", "after", "pre-?test", "post-?test", "same (subject|patient|person|sample|plant)", "repeated", "আগে", "পরে", "একই"]);
  const compare = has(q, ["compar", "differ", "effect", "versus", "vs", "group", "treatment", "control", "between", "mean", "তুলনা", "পার্থক্য", "প্রভাব", "গ্রুপ", "tulona", "parthokko"]);

  if (has(q, ["rmsd"])) add("md163_rmsd_graph", "Draws RMSD values that your MD program has already calculated.");
  if (has(q, ["gyration", "rg([^a-z]|$)"])) add("md164_rg_graph", "Draws radius of gyration values from your MD program.");
  if (has(q, ["sasa", "solvent.accessible"])) add("md165_sasa_graph", "Draws SASA values from your MD program.");
  if (has(q, ["sample size", "power", "how many (sample|subject|patient|people|repl)", "নমুনার আকার", "কতজন", "কয়টা নমুনা"])) add("a08_power", "Finds how many observations a study needs. It does not use a data file.");
  if (has(q, ["missing", "empty cell", "blank", "ফাঁকা"])) add("a06_missing", "Shows where cells are empty and how many.");
  if (has(q, ["outlier", "extreme", "unusual value"])) add("a05_outliers", "Marks values that need checking against the original record.", y ? { value: y.name } : {});
  if (has(q, ["normal"])) checks();
  if (has(q, ["equal varian", "homogen", "levene"])) add("a04_equal_variance", "Checks whether the groups have a similar spread.", yg);
  if (has(q, ["transform", "log ", "skew", "normali[sz]ation", "z-?score"])) add("a07_transform", "Rescales a column, for example with a logarithm.", y ? { value: y.name } : {});
  // Laboratory and field work: the words are specific, so they are matched first.
  const like = (...w: string[]) => usable.find((c) => c.kind === "numeric" && has(c.name.toLowerCase(), w))?.name;
  const fill = (o: Record<string, string | undefined>): Params => Object.fromEntries(Object.entries(o).filter(([, v]) => v)) as Params;
  const dose = like("dose", "conc"), od = like("abs", "^od", "signal", "viab");
  if (has(q, ["mtt", "viab", "cytotox", "cell surviv", "কোষ"])) add("d46_cell_viability", "Turns absorbances into percent viability and an IC50.", fill({ dose, signal: od }));
  if (has(q, ["ic50", "ec50", "ed50", "dose.?response"])) add("d39_dose_response", "Finds the dose that gives half of the full effect.", fill({ dose }));
  if (has(q, ["elisa", "standard curve", "unknown (sample|conc)"])) add("d43_standard_curve", "Reads concentrations of unknown samples from a standard curve.", fill({ conc: like("conc"), signal: od }));
  if (has(q, ["primer efficien", "dilution series"])) add("d45_primer_efficiency", "Checks how well a primer pair amplifies.");
  if (has(q, ["qpcr", "rt-?pcr", "ct value", "ΔΔct", "δδct", "ddct", "fold change", "gene expression"]) && !has(q, ["rna-?seq"])) add("d44_qpcr_ddct", "Compares gene expression between groups from Ct values.", g ? { group: g.name } : {});
  if (has(q, ["inhibitor", "(^|[^a-z])ki([^a-z]|$)", "enzyme inhib"])) add("d41_enzyme_inhibition", "Finds Ki and the type of inhibition.");
  if (has(q, ["michaelis", "vmax", "(^|[^a-z])km([^a-z]|$)", "enzyme kinetic"])) add("d40_michaelis_menten", "Finds Km and Vmax from reaction rates.");
  if (has(q, ["bmax", "(^|[^a-z])kd([^a-z]|$)", "saturation binding", "ligand binding"])) add("d42_saturation_binding", "Finds Kd and Bmax from a binding experiment.");
  if (has(q, ["western", "blot", "band intens", "densitometr"])) add("d49_band_intensity", "Compares protein levels after dividing by the loading control.", g ? { group: g.name } : {});
  if (has(q, ["growth curve", "growth rate", "doubling", "gompertz"])) add("d47_growth_curve", "Finds the growth rate, doubling time and maximum.", fill({ time: like("time", "hour", "day", "age"), size: like("^od", "size", "weight", "density") }));
  if (has(q, ["rcbd", "block design", "split.?plot", "dmrt", "duncan", "(^|[^a-z])lsd([^a-z]|$)", "field trial", "ব্লক"])) add("d50_field_trial", "Analyses a field trial in blocks and compares the treatment means with letters.", fill({ block: usable.find((c) => has(c.name.toLowerCase(), ["block", "^rep"]))?.name }));
  // Clinical and questionnaire work.
  const yesNo = usable.filter((c) => c.levels === 2), items = usable.filter((c) => c.kind === "numeric" && c.integer && c.levels <= 11).slice(0, 30).map((c) => c.name);
  const scale: Params = items.length > 2 ? { items } : {};
  if (has(q, ["surviv", "kaplan", "log-?rank", "time to (event|death|relapse)", "বেঁচে থাকা"]) && !has(q, ["cell surviv"])) add("e51_kaplan_meier", "Shows how many are still free of the event over time, and compares groups.", fill({ time: like("time", "day", "month", "year", "follow"), event: yesNo.find((c) => has(c.name.toLowerCase(), ["status", "event", "death", "dead", "died", "censor", "relapse"]))?.name }));
  if (has(q, ["(^|[^a-z])roc([^a-z]|$)", "(^|[^a-z])auc([^a-z]|$)", "cut-?off", "biomarker"])) add("e53_roc", "Measures how well a number separates people with and without a condition, and finds a cut-off.", fill({ truth: yesNo[0]?.name }));
  if (has(q, ["sensitivity", "specificity", "ppv", "npv", "predictive value", "diagnostic", "রোগ নির্ণয়"])) add("e54_diagnostic_accuracy", "Compares a yes/no test with the true condition.", yesNo.length > 1 ? { test: yesNo[0].name, truth: yesNo[1].name } : {});
  if (has(q, ["odds ratio", "relative risk", "risk ratio", "risk difference", "number needed", "(^|[^a-z])nnt", "exposure", "case.?control", "cohort", "ঝুঁকি"]) && !has(q, ["logistic", "regress"])) add("e55_risk_ratios", "Compares how often an outcome happens in exposed and unexposed people.", yesNo.length > 1 ? { exposure: yesNo[0].name, outcome: yesNo[1].name } : {});
  if (has(q, ["bland", "two methods", "method comparison", "agree.*(method|device|instrument)"])) add("e56_bland_altman", "Checks whether two ways of measuring give the same numbers.", values.length > 1 ? { first: values[0].name, second: values[1].name } : {});
  if (has(q, ["(^|[^a-z])icc([^a-z]|$)", "intraclass", "test.?retest", "(inter|intra).?rater", "raters?([^a-z]|$)"])) add("e60_icc", "Measures how closely raters or repeats agree on a numeric scale.");
  if (has(q, ["kappa", "krippendorff", "(inter|intra).?(rater|coder)", "raters?([^a-z]|$)", "coders?([^a-z]|$)"])) add("j127_kappa", "Measures how far raters agree on categories, beyond chance.");
  if (has(q, ["item analysis", "difficulty", "discrimination", "mcq", "exam question", "kr-?20"])) add("h90_item_analysis", "Finds test questions that are too easy, too hard or do not separate students.");
  if (has(q, ["harman", "common method"])) add("h100_harman", "Checks whether one factor dominates all the answers.", scale);
  if (has(q, ["factor anal", "(^|[^a-z])efa([^a-z]|$)", "kmo", "bartlett.*spher", "construct valid"]) && !has(q, ["confirmatory"])) add("h91_efa", "Finds which questionnaire items belong together.", scale);
  if (has(q, ["cronbach", "omega", "internal consist"]) || (has(q, ["reliab"]) && picks.length === 0)) add("h89_reliability", "Checks whether the items of one scale can be added up.", scale);
  if (has(q, ["moderation", "moderator", "moderating"])) add("h97_moderation", "Tests whether the effect of one variable depends on another.");
  if (has(q, ["likert", "survey", "questionnaire", "agree.*disagree", "জরিপ", "প্রশ্নমালা", "প্রশ্নপত্র"]) && !has(q, ["regress"])) {
    add("h88_likert", "Shows the answers to each question as percentages.", scale);
    if (picks.length < 3) { add("h89_reliability", "Checks whether the items of one scale can be added up.", scale); add("h91_efa", "Finds which items belong together.", scale); }
  }
  // Series over time, economics and business.
  const time = columns.find((c) => has(c.name.toLowerCase(), ["time", "date", "year", "month", "quarter", "week", "day", "বছর", "মাস", "তারিখ"]))?.name;
  const run = values.filter((c) => c.name !== time).map((c) => c.name), at: Params = time ? { time } : {}, one: Params = { ...at, ...(run[0] ? { value: run[0] } : {}) }, more: Params = { ...at, ...(run.length > 1 ? { values: run.slice(0, 4) } : {}) };
  if (has(q, ["difference.in.difference", "(^|[^a-z])did (analysis|regression|estimat|model|method|design)", "diff.in.diff", "policy (effect|impact|change|evaluation)", "নীতির প্রভাব"])) add("i113_did", "Compares the change in a treated group with the change in an untreated one.", at);
  if (has(q, ["event study", "abnormal return", "announcement"])) add("i114_event_study", "Measures how share prices reacted to an event.", at);
  if (has(q, ["capm", "sharpe", "(market|stock|share).*beta", "(^|[^a-z])beta of", "(stock|share|portfolio|fund).*(return|risk)", "শেয়ার"])) add("i116_capm", "Measures the risk of shares against the market and their return for that risk.", at);
  if (has(q, ["financial (ratio|statement|perform|analysis)", "liquidity", "profitab", "return on (equity|assets)", "(^|[^a-z])ro[ea]([^a-z]|$)", "balance sheet", "আর্থিক"])) add("i115_financial_ratios", "Works out profitability, liquidity, debt and growth from yearly accounts.", at);
  if (has(q, ["(^|[^a-z])rfm([^a-z]|$)", "customer.*(segment|group|value)", "segment.*customer", "ক্রেতা", "গ্রাহক"])) add("i117_rfm", "Sorts customers by how recently, how often and how much they buy.");
  if (has(q, ["(^|[^a-z])vif([^a-z]|$)", "breusch", "durbin", "heterosced", "heterosked", "autocorrel", "multicollinear", "regression (diagnostic|assumption)", "assumptions? of.*regress"])) add("i118_regression_diagnostics", "Checks whether the assumptions of a linear regression hold.");
  if (has(q, ["co-?integrat", "johansen", "(^|[^a-z])ardl", "bounds test", "long.run relation"])) add("i107_cointegration", "Tests whether series keep a stable long-run relation.", at);
  if (has(q, ["vecm", "error.correction"]) || has(q, ["johansen", "co-?integrat"])) add("i108_vecm", "Models a long-run relation and how fast each series returns to it.", more);
  if (has(q, ["granger", "(^|[^a-z])var model", "vector auto", "impulse resp"])) add("i106_var_granger", "Studies how several series influence each other over time.", more);
  if (has(q, ["stationar", "unit root", "(^|[^a-z])adf([^a-z]|$)", "kpss", "dickey"])) add("i104_stationarity", "Checks whether a series keeps a stable level.", { ...at, ...(run.length ? { values: run.slice(0, 4) } : {}) });
  if (has(q, ["s?arimax?([^a-z]|$)", "forecast", "future (value|sale|demand|price)", "পূর্বাভাস"])) add("i105_arima", "Forecasts a series from its own past.", one);
  if (has(q, ["season(al|ality)?([^a-z]|$)", "decompos", "ঋতু", "মৌসুম"])) add("i103_decomposition", "Splits a series into trend, season and the rest.", one);
  if (has(q, ["time.?series", "over time", "টাইম সিরিজ", "সময়ের সাথে"]) && !has(q, ["compar", "group", "তুলনা"]) && picks.length === 0) {
    add("i103_decomposition", "Splits a series into trend, season and the rest.", one); add("i104_stationarity", "Checks whether a series keeps a stable level.", { ...at, ...(run.length ? { values: run.slice(0, 4) } : {}) }); add("i105_arima", "Forecasts a series from its own past.", one);
  }
  // Texts, codes and networks. A column of texts has a different entry in nearly every row.
  const prose = columns.filter((c) => c.kind === "category" && c.levels > 0.8 * c.n), textual = (prose.find((c) => has(c.name.toLowerCase(), ["text", "comment", "answer", "review", "response", "opinion", "feedback", "মন্তব্য", "উত্তর", "মতামত"])) ?? prose.at(-1))?.name;
  const inText: Params = textual ? { text: textual } : {}, side = groups.find((c) => c.kind === "category" && c.name !== textual)?.name;
  if (has(q, ["word.?cloud", "(word|phrase|term) (frequenc|count)", "(frequent|common|used) (word|phrase|term)", "শব্দ"])) add("j119_word_frequency", "Counts the words or phrases used most and draws a word cloud.", inText);
  if (has(q, ["kwic", "concordance", "colloca", "in context", "words? (near|around|beside)"])) add("j120_kwic_collocation", "Shows every use of a word in its context and the words found near it.", inText);
  if (has(q, ["tf.?idf", "keyness", "key ?words?", "typical words?", "distinctive"])) add("j121_tfidf_keyness", "Finds the words that set one group of texts apart.", { ...inText, ...(side ? { group: side } : {}) });
  if (has(q, ["readab", "flesch", "lexical", "vocabulary", "type.token", "(^|[^a-z])mtld", "(hard|easy|difficult) to read"])) add("j124_diversity_readability", "Measures how varied the words are and how hard a text is to read.", inText);
  if (has(q, ["content analysis", "cod(e|ing) (count|frequenc)", "(count|coded).*(code|theme|passage|segment)", "co-?occurr"])) add("j125_content_analysis", "Counts codes or themes and compares groups.", fill({ codes: columns.find((c) => has(c.name.toLowerCase(), ["cod(e|es|ing)([^a-z]|$)", "theme", "categor"]))?.name }));
  if (has(q, ["correspondence anal"])) add("j128_correspondence_analysis", "Draws a map of how two sets of categories go together.", two.length > 1 && two.every((c) => c.kind === "category") ? { rows: two[0].name, cols: two[1].name } : {});
  if (has(q, ["social network", "network (anal|graph|map|density|central)", "centrality", "betweenness", "who (knows|is connected)", "নেটওয়ার্ক"])) add("j129_social_network", "Finds the most central members and the communities in a network.");
  if (picks.length === 0 && has(q, ["text (anal|mining|data)", "analy[sz]e.*(text|comment|interview|transcript)", "interview", "transcript", "open.?ended", "লেখা", "সাক্ষাৎকার"]) && !has(q, ["thematic", "sentiment"])) {
    add("j119_word_frequency", "Counts the words used most.", inText); add("j120_kwic_collocation", "Shows a word in its context.", inText); add("j125_content_analysis", "Counts codes, if the texts have been coded.");
  }
  // Many measurements at once, grouping and prediction.
  const all: Params = values.length > 1 ? { values: usable.filter((c) => c.kind === "numeric").map((c) => c.name) } : {}, by = groups.find((c) => c.kind === "category")?.name;
  const target = usable.find((c) => named(c) === 0)?.name ?? by, rest = usable.filter((c) => c.name !== target).map((c) => c.name);
  if (has(q, ["(^|[^a-z])pca([^a-z]|$)", "principal comp", "score plot", "biplot", "scree", "multivariate"])) add("f61_pca", "Summarises many measurements in a few axes and shows patterns between samples.", { ...all, ...(by ? { group: by } : {}) });
  if (has(q, ["discriminant", "(^|[^a-z])lda([^a-z]|$)"]) || (has(q, ["multivariate"]) && by)) add("f63_lda", "Finds the combination of measurements that best separates known groups.", { ...all, ...(by ? { group: by } : {}) });
  if (has(q, ["heat ?map", "hierarch.*cluster", "dendrogram", "cluster"])) add("f65_heatmap", "Shows the table as colours, with similar samples side by side.", all);
  if (has(q, ["k-?means", "dbscan", "cluster"]) && !has(q, ["hierarch"])) add("f66_kmeans_dbscan", "Divides the samples into clusters.", all);
  if (has(q, ["random forest", "machine learning", "feature importance", "important (predictor|variable|feature)", "মেশিন লার্নিং"])) add("f69_random_forest", "Predicts from many predictors and shows which matter most.", target && rest.length ? { y: target, predictors: rest } : {});
  if (has(q, ["cross.?valid", "confusion", "classif", "machine learning", "মেশিন লার্নিং"])) add("f71_cross_validation", "Measures how well a model predicts groups in rows it has not seen.", by ? { truth: by, predictors: usable.filter((c) => c.name !== by).map((c) => c.name) } : {});
  if (has(q, ["lasso", "ridge", "elastic.?net", "penali[sz]ed", "regulari[sz]", "multicollinear", "too many predictors"])) add("c38_ridge_lasso", "Regression for many or strongly related predictors.");
  if (has(q, ["ordinal", "multinomial", "ordered categor", "likert.*regress"])) add("c33_ordinal_multinomial", "Relates an outcome with three or more categories to predictors.");
  if (has(q, ["poisson", "negative binomial", "count data", "count regress", "rate ratio"])) add("c34_count_regression", "Relates a count to one or more predictors.");
  if (has(q, ["nonlinear", "non-linear", "curve fit", "exponential", "half.?life", "decay"])) add("c35_nonlinear_fit", "Fits a curve such as decay, growth or a rise to a plateau.", values.length > 1 ? { x: values[0].name, y: values[1].name } : {});
  const xy: Params = values.length > 1 ? { x: values[0].name, y: values[1].name } : {};
  const isTwo = (c: Column) => c.levels === 2;
  if (picks.length === 0 && has(q, ["logistic"]) || picks.length === 0 && (has(q, ["regress", "predict", "রিগ্রেশন"]) && usable.some((c) => isTwo(c) && named(c) === 0))) {
    const o = usable.filter(isTwo)[0];
    add("c32_logistic", "Relates a yes/no outcome to one or more predictors.", o ? { y: o.name } : {});
  } else if (picks.length === 0 && !has(q, ["cox", "hazard"]) && has(q, ["regress", "predict", "রিগ্রেশন"])) {
    add("c29_simple_regression", "One numeric outcome and one numeric predictor. Choose which is which.");
    add("c30_multiple_regression", "One numeric outcome and several predictors together.");
    add("c31_hierarchical_regression", "Tests whether extra predictors explain more.");
  }
  if (has(q, ["correlat", "relationship", "association", "সম্পর্ক"]) && !(nums.length === 0 && two.length === 2)) {
    add("c25_pearson", "Measures how closely two numeric columns follow a straight line.", xy);
    add("c26_spearman_kendall", "The same question for ranked or skewed data.", xy);
    if (has(q, ["partial", "controlling", "adjust"])) add("c27_partial", "Correlation after removing what other variables explain.", xy);
    if (values.length > 2) add("c28_corr_matrix", "Shows all the numeric columns at once.", { values: values.slice(0, 12).map((c) => c.name) });
  }
  if (has(q, ["percent", "frequen", "count", "how many", "শতকরা", "কতগুলো"]) && picks.length === 0) add("a02_frequency", "Counts each category, with percentages.", groups[0] ? { row: groups[0].name, ...(groups[1] ? { column: groups[1].name } : {}) } : {});
  if (has(q, ["yes.?no", "categor", "proportion", "chi"]) && two.length === 2) {
    const p = { row: two[0].name, column: two[1].name };
    add("b23_chi_square", `Tests whether ${two[0].name} and ${two[1].name} are related.`, p);
    if (two.every((c) => c.levels === 2)) add("b24_fisher_mcnemar", "The same question when some counts are small.", p);
  }
  if (paired && picks.length === 0) {
    if (values.length > 2 || has(q, ["three", "repeated", "several time", "তিন"])) {
      add("b16_rm_anova", "The same subjects measured three or more times, one column per measurement."); add("b21_friedman", "The same design when repeated-measures ANOVA is not suitable.");
    } else {
      const p: Params = values.length === 2 ? { first: values[0].name, second: values[1].name } : {};
      add("b11_paired_t", "The same subjects measured twice, with the two measurements in separate columns.", p); add("b13_wilcoxon", "The same design when a paired t-test is not suitable.", p);
    }
  }
  const later = LATER.filter(([w]) => has(q, w)).map(([, n]) => PLANNED.find((p) => p.name.toLowerCase().includes(n))).filter((p) => !!p);
  const structure = picks.length === 0 && (later.length ? has(q, ["compare", "group", "তুলনা"]) : compare || !q.trim() || columns.length > 0);
  if (structure) {
    if (compare && two.length === 2 && y && has(q, ["two factor", "interaction", "both", "two-?way", "দুই ফ্যাক্টর"])) add("b15_two_way_anova", `Studies ${two[0].name} and ${two[1].name} together, including their interaction.`, { value: y.name, factor1: two[0].name, factor2: two[1].name });
    if (y && g && g.levels === 2) {
      add("b10_unpaired_t", `Compares the mean of ${y.name} between the two groups in ${g.name}.`, yg); add("b12_mann_whitney", "The same comparison when a t-test is not suitable.", yg); checks();
    } else if (y && g) {
      add("b14_one_way_anova", `Compares the mean of ${y.name} across the groups in ${g.name}.`, yg); add("b20_kruskal", "The same comparison when ANOVA is not suitable.", yg); checks();
    } else if (!y && two.length === 2) {
      const p = { row: two[0].name, column: two[1].name };
      add("b23_chi_square", `Tests whether ${two[0].name} and ${two[1].name} are related.`, p);
      if (two.every((c) => c.levels === 2)) add("b24_fisher_mcnemar", "The same question when some counts are small.", p);
    } else if (compare && columns.length === 0) { add("b10_unpaired_t", "Compares the means of two separate groups."); add("b14_one_way_anova", "Compares the means of three or more groups."); add("b11_paired_t", "The same subjects measured twice."); }
    if (y) add("a01_descriptives", "Mean, SD and other summaries, a sensible first look.", { values: values.slice(0, 6).map((c) => c.name), ...(g ? { group: g.name } : {}) });
  }
  const parts: string[] = [];
  if (later.length) parts.push(`${later.map((p) => p.name).join(" and ")} ${later.length > 1 ? "fit" : "fits"} what you describe but ${later.length > 1 ? "are" : "is"} not available on this site yet.`);
  if (picks.length) parts.push(columns.length ? "These fit your question and the columns in your file. Check that the chosen columns are the ones you mean." : "These fit your question. Open a data file for suggestions that match your columns.");
  else if (!later.length) parts.push("I could not match that to an analysis. Try naming what you measured and what you want to compare, for example “compare plant height between three fertilisers”.");
  return { text: parts.join(" "), picks: picks.slice(0, 4) };
}

/** Keeps only settings that exist for this analysis and columns that exist in this file. */
export function safeParams(e: Entry, params: Params, columns: Column[]): Params {
  const out: Params = {};
  for (const i of e.inputs) {
    const v = params[i.key];
    const fits = (n: unknown) => columns.some((c) => c.name === n && (i.kind !== "numeric" || c.kind === "numeric"));
    const one = Array.isArray(v) ? v[0] : v;
    if (i.type === "column" && one !== undefined && fits(one)) out[i.key] = one;
    if (i.type === "columns" && Array.isArray(v)) out[i.key] = v.filter(fits);
  }
  return out;
}
