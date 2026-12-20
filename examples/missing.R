# Compare the default behavior with explicit removal of missing entries.
x <- c(a = 2, b = NA, c = 4)
c(all = mean(x), observed = mean(x, na.rm = TRUE))
