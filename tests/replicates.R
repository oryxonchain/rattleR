args <- commandArgs(trailingOnly = TRUE)
source(args[1L])
x <- read_replicates(args[2L])
s <- study(x)

# Freeze the readings themselves, so changing two values while preserving a
# sample mean cannot silently redefine the reference study.
stopifnot(
    identical(x$Sample, c("S1", "S2", "S3")),
    identical(x$A, c(80, 94, 100)),
    identical(x$B, c(82, 96, NA_real_)),
    identical(s$missing_b, c(S1 = FALSE, S2 = FALSE, S3 = TRUE)),
    identical(s$n_samples, 3L),
    identical(s$n_readings, 5L),
    identical(s$samples, c(S1 = 81, S2 = 95, S3 = 100)),
    identical(s$equal, (81 + 95 + 100) / 3),
    identical(s$pooled, (80 + 82 + 94 + 96 + 100) / 5),
    identical(s$equal, 92),
    identical(s$pooled, 90.4)
)

# A real zero is retained. A missing B must work on any row.
fixture <- function(lines) {
    path <- tempfile(fileext = ".csv")
    on.exit(unlink(path))
    writeLines(lines, path)
    read_replicates(path)
}
other <- study(fixture(c("Sample,A,B", "S1,10,NA", "S2,40,0")))
stopifnot(identical(other$samples, c(S1 = 10, S2 = 20)),
          identical(other$equal, 15), identical(other$n_readings, 3L))

reject <- function(...) {
    result <- tryCatch(fixture(c(...)), error = identity)
    stopifnot(inherits(result, "error"))
}
reject("Sample,A,B")
reject("Sample,B,A", "S1,10,20")
reject("Sample,A,B", "S1,1,2", "S1,3,4")
reject("Sample,A,B", ",1,2")
reject("Sample,A,B", "NA,1,2")
reject("Sample,A,B", "S1,NA,5")
reject("Sample,A,B", "S1,Inf,1")
reject("Sample,A,B", "S1,1,NaN")
reject("Sample,A,B", "S1,1,-Inf")
reject("Sample,A,B", "S1,1,invalid")
