# Run with GNU R 4.6.2 and the recommended libraries shipped with this release.
stopifnot(as.character(getRversion()) == "4.6.2")
Sys.setlocale("LC_COLLATE", "C")
pkgs <- installed.packages(priority = c("base", "recommended"), noCache = TRUE)
pkgs <- pkgs[!duplicated(pkgs[, "Package"]), , drop = FALSE]
stopifnot(nrow(pkgs) == 29L)
records <- list()
for (pkg in sort(pkgs[, "Package"])) {
    ns <- asNamespace(pkg)
    for (id in sort(getNamespaceExports(ns))) {
        obj <- getExportedValue(ns, id)
        formalsText <- if (typeof(obj) == "closure") paste(names(formals(obj)), collapse = ",") else ""
        if (!nzchar(formalsText)) formalsText <- "-"
        records[[length(records) + 1L]] <- data.frame(
            package = pkg, version = pkgs[pkg, "Version"], name = id,
            kind = typeof(obj), parameters = formalsText
        )
    }
}
save_table <- function(tab, file) {
    write.table(tab, file.path("map", file), row.names = FALSE, quote = FALSE,
                sep = "\t", fileEncoding = "UTF-8", eol = "\n")
}
all <- do.call(rbind, records)
save_table(all, "exports.tsv")
summary <- data.frame(package=pkgs[, "Package"], version=pkgs[, "Version"],
                      priority=pkgs[, "Priority"],
                      exports=vapply(pkgs[, "Package"], function(p) sum(all$package == p), integer(1)))
save_table(summary[order(summary$package), ], "packages.tsv")
cat(nrow(all), "exported bindings in", nrow(pkgs), "namespaces\n")
