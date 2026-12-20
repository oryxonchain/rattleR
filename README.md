# rattleR

rattleR is an experimental port of selected R operations to [Rattle](https://github.com/anthropics/rattle). The goal is to let a researcher trace a value in a chart back to the rows and calculation that produced it.

The [command line](engine/README.md) evaluates named numeric vectors, arithmetic and summaries with explicit handling of missing values. A separate Rattle program proves a calculation on fixed inputs. General R scripts, spreadsheet imports and chart rendering are outside the current prototype.

## Try an expression

With a recent Rust toolchain, run these commands from the repository root.

```sh
cargo build --locked --offline
printf '%s\n' 'mean(c(2, NA, 4))' | target/debug/rattleR
printf '%s\n' 'mean(c(2, NA, 4), na.rm = TRUE)' | target/debug/rattleR
target/debug/rattleR < examples/missing.R
```

The first mean returns **`NA`**. Setting `na.rm = TRUE` drops the missing entry, so the second mean is **`3`**. The [sample script](examples/missing.R) reports both results as `c(all = NA, observed = 3)`. If all entries are removed, the mean is `NaN`.

The same source builds with [Rattle on Linux](https://github.com/oryxonchain/rattleR/actions/workflows/expressions.yml). See the [CLI guide](engine/README.md) for supported syntax, native build instructions and limits.

## Why the averaging rule matters

The [example data](examples/replicates.csv) contain three independent samples. Each has two readings except S3, whose second reading is missing.

| Sample | Reading A | Reading B | Sample mean |
| --- | ---: | ---: | ---: |
| S1 | 80% | 82% | 81% |
| S2 | 94% | 96% | 95% |
| S3 | 100% | NA | 100% |

Giving each sample equal weight yields **92.0%**. Pooling the five readings yields **90.4%** because S3 gets only one fifth of the weight. The choice of which unit to average belongs to the researcher. These data are synthetic.

Try both calculations in the CLI by passing this script on standard input.

```r
s1 <- c(80, 82)
s2 <- c(94, 96)
s3 <- c(100, NA)
samples <- c(mean(s1), mean(s2), mean(s3, na.rm = TRUE))
c(equal = mean(samples), pooled = mean(c(s1, s2, s3), na.rm = TRUE))
```

This returns `c(equal = 92, pooled = 90.4)`. The [original scalar example](examples/weights.R) computes the same equal-weight result.

The [Rattle program](examples/study/src/main.rt) encodes equal sample weights. It proves that the numerator is 5,520 and returns 92 after division by 60. Change only the required return value to 93 and the proof fails. The [proof workflow](https://github.com/oryxonchain/rattleR/actions/workflows/rattle.yml) checks the failed return condition and compares two successful builds byte for byte.

## Run the checks

Run these commands from the repository root. Each check has its own dependencies and scope.

| Command | Requirements | What it checks |
| --- | --- | --- |
| `make check-repo` | Git, Make and Python 3.11+ | Local documentation links, the [R inventory](map/README.md) and the reference manifest |
| `make check` | [Debian 13 x86-64 dependencies](reference/README.md) | Compares GNU R with the [scalar](reference/scalars.tsv), [vector](reference/vectors.tsv) and [study](reference/expected.tsv) transcripts |
| `make check-offline` | Archives cached by `make check` | Repeats the reference checks without downloads |
| `make check-cli` | Cargo, Rust and Python 3.11+ | Tests the expression tree, scalar and vector results, warnings, input limits and error positions |
| `make check-native` | [Linux toolchain](kernel/README.md#run-the-proof) | Builds the CLI with Rattle and runs the [CLI checks](tests/test_cli.py) and [vector comparisons](tests/test_vectors.py) |
| `make check-kernel` | Python 3.11+ and a Rust compiler with `round_ties_even` | Tests the arithmetic and rounding expressions compiled as Rust |
| `make check-proof` | [Linux x86-64 with AVX2 and the proof dependencies](kernel/README.md) | Checks the Rattle contracts, runs the program twice and rejects the false claim |
| `z3 proof/flask-mean.smt2` | Z3 | Checks the [separate arithmetic model](proof/README.md) for the mean, label and bar width |

The reference runner downloads a pinned GNU R runtime. After `make check` and `make check-cli`, run `python3 tests/check_vector_grid.py` for an [additional sweep](reference/README.md#vector-expressions) of argument combinations and precision boundaries. To compare another implementation against it, see the [transcript format](reference/README.md#comparing-results).

## What the proof covers

The fixed study proof covers arithmetic on encoded readings. The interpreter has a separate Rattle safety check. Its [numerical tests](reference/README.md#vector-expressions) compare selected results with GNU R 4.6.2. Full equivalence remains unproved. The [study test](tests/test_rattle.py) separately checks those readings against the CSV. The proof leaves file parsing, the sampling plan, chart rendering and the accuracy of source data outside its scope.

The default compiler is a checksum-pinned community build. Read the [toolchain and trust assumptions](kernel/README.md#toolchain-and-assumptions) before interpreting the results. This research prototype cannot certify a study.
