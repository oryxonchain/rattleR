# Numeric expressions and vectors

The command reads a UTF-8 program from standard input and prints its final value. Each invocation starts with an empty set of variables. The evaluator interprets its own expression tree. It never passes the input to GNU R, a shell or a host language interpreter.

## Try it

Run from the repository root with a recent Rust toolchain, Python 3.11+ and Make.

```sh
make check-cli
target/debug/rattleR < examples/missing.R
printf '%s\n' 'is.na(c(a = 2, b = NA, c = NaN))' | target/debug/rattleR
printf '%s\n' 'abs(x = -7L)' | target/debug/rattleR --typed
printf '%s\n' 'c(a = 2, b = NA, c = 4)' | target/debug/rattleR --fields
```

The [missing data example](../examples/missing.R) returns `c(all = NA, observed = 3)`. The second command gives `c(a = FALSE, b = TRUE, c = TRUE)`. Both `NA` and `NaN` count as missing, but they remain distinct values. A final assignment also returns its value.

| Output | Example | Meaning |
| --- | --- | --- |
| Default | `c(all = NA, observed = 3)` | Compact display for a person reading the result |
| `--typed` | `integer    7` | Type and display text, separated by a tab |
| `--fields` | `double    3    2,NA,4    a,b,c    010` | Type, length, values, names and missing mask, separated by tabs |

The examples show spaces in place of tabs. In `--fields`, a dash means the vector has no names attribute. An empty name between commas means that position is unnamed. A zero-length vector has empty value and mask fields. Preserve the final tab when reading such a row. The display format can omit type details. Use the [structured comparison](../reference/README.md#vector-expressions) for testing.

## Supported syntax

| Form | Behavior |
| --- | --- |
| Constants | Finite decimal doubles including `.5`, `1.` and `2.5e-1`. Whole digits followed by `L` produce an integer up to 2147483647. Also `TRUE`, `FALSE`, `NA`, `NA_integer_`, `NA_real_`, `NaN`, `Inf` and `NULL`. |
| Names | Start with an ASCII letter or dot. Continue with ASCII letters, digits, dots or underscores. A dot followed by a digit starts a number. Reserved words are excluded. |
| Assignment | A name followed by `<-` or `=` at the start of a statement. Variables can be reassigned. |
| Arithmetic | Parentheses, unary `+` and `-`, binary `+`, `-`, `*`, `/`, `^` and `**`. Power associates to the right and binds more tightly than a prefix sign. |
| Lines | `#` starts a comment. A newline or semicolon ends a complete statement. Inside parentheses or after an operator a newline continues the expression. |
| Construction | `c(...)` flattens numeric vectors and combines names. Duplicate names are retained. `c()` returns `NULL`. `logical()`, `integer()`, `numeric()` and `double()` take an optional nonnegative whole numeric length and fill with false or zero. |
| Inspection | `length(x)` counts every position, including missing entries. `is.na(x)` returns one logical per position and keeps the names. |
| Math | `abs(x)`, `sqrt(x)` and `log(x, base)` act element by element. The default logarithm is natural. Exact argument names match before positional arguments. |
| Summaries | `mean(x)` accepts one vector. `sum(...)`, `min(...)` and `max(...)` accept multiple inputs. Use the exact name `na.rm` once with a single nonmissing logical value. The default is `FALSE`. |

## What happens to the data

Concatenation promotes logical values to integers and integers to doubles as needed. `c(TRUE, 2L, NA)` is an integer vector containing `1`, `2` and a missing integer. The vector carries one type even when it has no elements. The [representation](src/vector.rs) keeps a typed missing entry separate from a floating-point NaN.

Binary arithmetic repeats the shorter operand to the length of the longer one. Either input having length zero gives a zero-length result. Names come from a full-length operand, preferring the left when both qualify. **Names do not align observations.** In `c(a = 1, b = 2) + c(b = 10, a = 20)`, the result is `c(a = 11, b = 22)`. An incomplete repeat produces a warning. An exact repeat is silent.

Logical arithmetic promotes to integer. Integer addition, subtraction and multiplication preserve integers unless a double participates. Integer overflow gives a missing integer and a warning. Division and power produce doubles. Division by zero can produce infinities or NaN. A negative square root produces NaN and a warning.

| Expression | Result | Warning |
| --- | --- | --- |
| `mean(c(2, NA, 4))` | `NA` | None |
| `mean(c(2, NA, 4), na.rm = TRUE)` | `3` | None |
| `mean(c(NA, NaN), na.rm = TRUE)` | `NaN` | None |
| `sum(integer(0))` | Integer `0` | None |
| `min(numeric(0))` | `Inf` | No nonmissing arguments |
| `max(NA, na.rm = TRUE)` | `-Inf` | No nonmissing arguments |

The [summary code](src/reduce.rs) uses [extended precision](src/extended.rs) within a vector to reproduce the pinned x86-64 runtime's accumulation and mean correction. Separate arguments to `sum` round separately. For example, `sum(c(1e16, 1, -1e16))` gives `1` and `sum(1e16, 1, -1e16)` gives `0`. Other platforms can differ in rounding and which missing value survives a mixture of `NA` and `NaN`.

## Errors and limits

```sh
printf '%s\n' 'x <- 2' '  median(x)' | target/debug/rattleR
```

This exits with status 1, writes `line 2, column 3: unsupported function 'median'` to standard error and leaves standard output empty. The CLI uses status 2 for usage or input stream errors. A successful program writes any warnings in order to standard error, one per line prefixed with `warning: `. A failed program discards partial results and pending warnings. Locations count lines and characters from one. A tab counts as one character. The tree stores half-open UTF-8 byte ranges.

| Limit | Scope |
| --- | --- |
| 8,192 bytes | Source text. The CLI reads one extra byte to detect oversized input. |
| 1,024 tokens | Includes line breaks |
| 64 levels | Active expressions, counting the outermost expression |
| 4,096 elements and 32,768 name bytes | Each vector |
| 65,536 elements and 262,144 name bytes | All intermediate values, including copies in assignments and variable references |

This subset excludes strings, indexing, data frames, files, control flow, packages and arbitrary calls. It rejects omitted arguments, partial argument matching, trimmed means, fractional constructor lengths and the `recursive` and `use.names` options to `c`. The evaluator is eager. A public execution service would also need isolation and resource controls.

## Build with Rattle

Use the [Linux prerequisites](../kernel/README.md#run-the-proof) and run `make check-native`. This builds [the CLI](../native/BUILD.bazel) and runs the [CLI checks](../tests/test_cli.py) and [vector comparisons](../tests/test_vectors.py) against `bazel-bin/native/rattleR`. The first build needs network access. The Bazel option `checked=off` disables reuse of upstream proof bundles.

Both compilers consume the same [source](src/lib.rs). Rattle accepts `.rs` modules in its [Rust dialect](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/tests/dialect/README.md). Cargo provides a quick local build. The Rattle safety check and the comparison against GNU R have separate scopes. Full numerical equivalence remains unproved.
