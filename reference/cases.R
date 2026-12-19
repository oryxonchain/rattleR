# Emit a stable, flat transcript for atomic vectors and NULL.
args <- commandArgs(trailingOnly = TRUE)
source(args[1L])
x <- read_replicates(args[2L])
s <- study(x)
options(width = 1000L, warn = 0L)

encode <- function(x) {
    text <- capture.output(dput(x, control = c("keepNA", "keepInteger", "digits17")))
    paste(text, collapse = " ")
}

record <- function(id, expression) {
    messages <- character()
    failure <- NULL
    value <- tryCatch(
        withCallingHandlers(force(expression), warning = function(w) {
            messages <<- c(messages, conditionMessage(w))
            invokeRestart("muffleWarning")
        }),
        error = function(e) {
            failure <<- conditionMessage(e)
            NULL
        }
    )
    fields <- c(id, encode(unname(value)), typeof(value), encode(names(value)),
                encode(unname(is.na(value))), encode(messages), encode(failure))
    stopifnot(!any(grepl("[\t\r\n]", fields)))
    writeLines(paste(fields, collapse = "\t"))
}

writeLines("case\tvalue\ttype\tnames\tmissing\twarnings\terror")
record("study.samples", s$samples)
record("study.n_samples", s$n_samples)
record("study.n_readings", s$n_readings)
record("study.b", setNames(x$B, x$Sample))
record("study.missing_b", s$missing_b)
record("study.equal", s$equal)
record("study.pooled", s$pooled)
record("mean.propagate_na", mean(x$B))
record("mean.omit_na", mean(x$B, na.rm = TRUE))
record("mean.all_missing", mean(NA_real_, na.rm = TRUE))
record("sum.empty", sum(integer()))
record("sum.zero", sum(0))
record("subset.empty", s$samples[FALSE])
record("subset.reorder", s$samples[c("S3", "S1", "S1")])
record("logical.three_valued", c(TRUE, FALSE, NA) & NA)
record("vector.nonfinite", c(NA_real_, NaN, Inf, -Inf))
record("vector.null", NULL)
record("vector.escaped", setNames("a\tb\nc", "quoted \"name\""))
record("warning.recycle", 1:3 + 1:2)
record("warning.overflow", .Machine$integer.max + 1L)
record("warning.ordered", {sqrt(-1); as.numeric("x")})
record("error.non_numeric", 1L + "invalid")
record("error.out_of_bounds", s$samples[[4L]])
record("error.after_warning", {sqrt(-1); stop("invalid result")})
