# rattleR

rattleR is an experimental port of selected R operations to [Rattle](https://github.com/anthropics/rattle). The goal is to let a researcher trace a value in a chart back to the rows and calculation that produced it.

Today you can run GNU R reference tests and build a Rattle program that proves one calculation on fixed inputs. This prototype cannot yet execute general R scripts, import spreadsheets or render charts.

## Why the averaging rule matters

The [example data](examples/replicates.csv) contain three independent samples. Each has two readings except S3, whose second reading is missing.

| Sample | Reading A | Reading B | Sample mean |
| --- | ---: | ---: | ---: |
| S1 | 80% | 82% | 81% |
| S2 | 94% | 96% | 95% |
| S3 | 100% | NA | 100% |

Giving each sample equal weight yields **92.0%**. Pooling the five readings yields **90.4%** because S3 gets only one fifth of the weight. The choice of which unit to average belongs to the researcher. These data are synthetic.

The [Rattle program](examples/study/src/main.rt) encodes equal sample weights. It proves that the numerator is 5,520 and returns 92 after division by 60. Change only the required return value to 93 and the proof fails. The [proof workflow](https://github.com/oryxonchain/rattleR/actions/workflows/rattle.yml) checks the failed return condition and compares two successful builds byte for byte.

## Run the checks

Run these commands from the repository root. Each check has its own dependencies and scope.

| Command | Requirements | What it checks |
| --- | --- | --- |
| `make check-repo` | Git, Make and Python 3.11+ | Local documentation links, the [R inventory](map/README.md) and the reference manifest |
| `make check` | [Debian 13 x86-64 dependencies](reference/README.md) | Runs the study and compares two GNU R runs with the [expected results](reference/expected.tsv) |
| `make check-offline` | Archives cached by `make check` | Repeats the reference checks without downloads |
| `make check-kernel` | Python 3.11+ and a Rust compiler with `round_ties_even` | Tests the arithmetic and rounding expressions compiled as Rust |
| `make check-proof` | [Linux x86-64 with AVX2 and the proof dependencies](kernel/README.md) | Checks the Rattle contracts, runs the program twice and rejects the false claim |
| `z3 proof/flask-mean.smt2` | Z3 | Checks the [separate arithmetic model](proof/README.md) for the mean, label and bar width |

The reference runner downloads a pinned GNU R runtime. To compare another implementation against it, see the [transcript format](reference/README.md#comparing-results).

## What the proof covers

The proof covers arithmetic on encoded readings. The [study test](tests/test_rattle.py) separately checks those readings against the CSV. The proof leaves file parsing, the sampling plan, chart rendering and the accuracy of source data outside its scope.

The default compiler is a checksum-pinned community build. Read the [toolchain and trust assumptions](kernel/README.md#toolchain-and-assumptions) before interpreting the results. This research prototype cannot certify a study.
