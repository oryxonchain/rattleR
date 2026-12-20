# GNU R reference

The reference targets Debian 13 on x86-64 with Python 3.11 or later. For a minimal Debian installation, install the command line tools and shared libraries as root.

```sh
apt-get update
apt-get install -y --no-install-recommends ca-certificates curl dpkg git make python3 tzdata \
  libblas3 liblapack3 libbz2-1.0 libdeflate0 libgomp1 libicu76 liblzma5 \
  libpcre2-8-0 libreadline8t64 libtirpc3t64 libzstd1 zlib1g
```

From the repository root, run as a regular user.

```sh
make check
```

The first run fetches 16 binary packages from [CRAN for Debian](https://cran.r-project.org/bin/linux/debian/trixie-cran46/). The file [linux-amd64.sha256](linux-amd64.sha256) records filenames and SHA-256 digests from the CRAN package index. The runner checks each archive before extraction, including cached copies in `build/debs/`. Use `--offline` to require a full cache. A missing package or digest mismatch stops the run.

Each invocation extracts a fresh R installation under `build/`. Each R process runs with a separate temporary home, vanilla startup, a single library tree, the C locale, English messages, UTC and single-threaded numerical libraries. No system R installation or user configuration is needed.

[environment.tsv](environment.tsv) records the expected runtime and all 29 base and recommended package versions. The host still supplies its system libraries. For a reference upgrade, review the archive digests, manifest and [package map](../map/packages.tsv) together.

## Independent samples

In [replicates.csv](../examples/replicates.csv), each row is an independent sample and columns A and B are technical readings in percent. Only S3 lacks B. A missing B leaves one observed reading for that sample. Zero is a measurement.

| Sample | Calculation | Sample mean | Weight in the planned mean | Weight if pooled |
| --- | --- | ---: | ---: | ---: |
| S1 | (80 + 82) / 2 | 81% | 1/3 | 2/5 |
| S2 | (94 + 96) / 2 | 95% | 1/3 | 2/5 |
| S3 | 100 / 1 | 100% | 1/3 | 1/5 |

The planned mean is (81 + 95 + 100) / 3 = **92.0%** for three independent samples. Pooling gives (80 + 82 + 94 + 96 + 100) / 5 = **90.4%** for five readings. Pooling reduces the weight of S3 and moves the result down by **1.6 percentage points**.

[The study tests](../tests/replicates.R) check the raw readings, missingness, both denominators and both means against the hand calculations.

## Scalar expressions

[scalars.R](scalars.R) contains fixed GNU R expressions. The reference runner compares their IDs, types and values with [scalars.tsv](scalars.tsv). The source column goes only to the [rattleR CLI](../engine/README.md). Literal `\n` and `\r` in that column encode newlines and carriage returns.

`make check-cli` compares the CLI output with this transcript without starting R. It checks integer text and double values at binary64 precision, including the sign of zero. The scalar transcript covers finite success cases. It is separate from the six-field comparison below.

## Vector expressions

[vectors.R](vectors.R) records a fixed set of expressions in [vectors.tsv](vectors.tsv). GNU R executes each trusted expression and writes its source, result and warnings. Both reference checks compare the full file byte for byte. They never send CLI input to GNU R.

The [comparison tests](../tests/test_vectors.py) run the same sources through the CLI with `--fields`. Each row pairs a case ID and source with the following fields.

| Field | Comparison |
| --- | --- |
| Type and length | Exact, including `NULL` versus a typed zero-length vector |
| Values | Logical and integer values, `NA`, `NaN`, `Inf`, `-Inf` and the sign of zero must match exactly |
| Finite doubles | Absolute tolerance 0 and relative tolerance `1e-14` using the larger absolute magnitude. Even the smallest positive subnormal must remain distinct from zero. |
| Names | Exact order, including duplicate and empty names. A dash means the attribute is absent. |
| Missing | One digit per element, with `1` for either `NA` or `NaN` |
| Warnings | Exact messages in order, separated by a space, a vertical bar and a space in the file. A dash means none. |

The tests deliberately alter a result, its type, names, length, missing mask and warning order to exercise the comparator. These rules apply to vector cases. The separate study format below uses exact strings throughout.

For a wider comparison, run `make check` to populate the cache and `make check-cli` to build the executable. Then run this command from the repository root.

```sh
python3 tests/check_vector_grid.py
```

The [sweep](../tests/check_vector_grid.py) combines fixed operands and a seeded set of very small and very large numbers. It checks the frozen transcript first, then compares the extra expressions with the cached GNU R installation. Pass `bazel-bin/native/rattleR` as the final argument to check a completed native build. Results involving extended precision or mixtures of `NA` and `NaN` can depend on the runtime and platform.

## Comparing results

Run `make check` to populate the package cache. Then `make check-offline` repeats the tests without downloading anything. Both commands require a matching runtime manifest, run the study assertions, launch the [cases](cases.R) in two separate R processes and compare both transcripts with the [frozen results](expected.tsv). The tests also supply the wrong pooled mean to the command line and require it to fail for that specific mismatch.

To evaluate another implementation, produce a UTF-8 TSV with the same header and case IDs. The runner reads the file as data and never evaluates its contents.

```sh
python3 tools/check_reference.py --candidate path/to/results.tsv
```

The six comparison fields are exact strings. Each case describes an atomic vector or `NULL`. Case order may vary. Missing, repeated or extra IDs fail the comparison.

| Field | Encoding |
| --- | --- |
| value | Unnamed value in GNU R `dput` format with integer suffixes, typed missing values and 17 significant digits for doubles |
| type | `typeof` of the returned value |
| names | Vector names in order, including duplicates, or `NULL` |
| missing | Unnamed `is.na` mask in element order |
| warnings | Character vector of messages in order, or `character(0)` |
| error | Error message or `NULL`. A failed expression uses a `NULL` value and retains earlier warnings. |

The display rounds 90.400000000000006 to 90.4%. The comparison preserves the full recorded precision. Keep the expected file under review. A normal check never rewrites it.

This suite covers the selected GNU R behavior only. It does not run a Rattle proof checker or establish compatibility for arbitrary R programs.
