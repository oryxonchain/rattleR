# Only report properties that should survive moving the installation.
stopifnot(identical(.libPaths(), .Library))
pkgs <- installed.packages(lib.loc = .Library, noCache = TRUE)
pkgs <- pkgs[order(pkgs[, "Package"]), , drop = FALSE]
metadata <- c(
    R = as.character(getRversion()),
    platform = R.version$platform,
    arch = R.version$arch,
    os = R.version$os,
    locale = Sys.getlocale(),
    language = Sys.getenv("LANGUAGE"),
    timezone = Sys.timezone(),
    precision_bits = .Machine$double.digits,
    packages = nrow(pkgs)
)
writeLines(c("field\tvalue", paste(names(metadata), metadata, sep = "\t"),
             paste(paste0("package.", pkgs[, "Package"]), pkgs[, "Version"], sep = "\t")))
