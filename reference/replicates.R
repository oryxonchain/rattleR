# Each row is one independent sample. B may be missing. A must be present.
read_replicates <- function(path) {
    x <- read.csv(path, colClasses = c("character", "numeric", "numeric"),
                  na.strings = "NA", check.names = FALSE, row.names = NULL,
                  fill = FALSE, strip.white = FALSE)
    if (!identical(names(x), c("Sample", "A", "B")) || nrow(x) == 0L)
        stop("expected a nonempty Sample,A,B table")
    if (anyNA(x$Sample) || any(!nzchar(trimws(x$Sample))) || anyDuplicated(x$Sample))
        stop("sample identifiers must be present and unique")
    if (any(!is.finite(x$A)) || any(is.nan(x$B)) || any(is.infinite(x$B)))
        stop("expected finite A and either finite B or NA")
    x
}

study <- function(x) {
    readings <- as.matrix(x[c("A", "B")])
    rownames(readings) <- x$Sample
    per_sample <- rowMeans(readings, na.rm = TRUE)
    list(
        samples = per_sample,
        n_samples = length(per_sample),
        n_readings = sum(!is.na(readings)),
        missing_b = setNames(is.na(x$B), x$Sample),
        equal = mean(per_sample),
        pooled = mean(readings, na.rm = TRUE)
    )
}
