# rattleR

rattleR is an experimental port of selected R operations to [Rattle](https://github.com/anthropics/rattle). The first application is a chart editor where you can trace a plotted number back to its input rows.

## The question

How can someone tell whether a chart follows the analysis plan? Consider three samples with two measurements each except for one missing value.

| Sample | A | B | Sample mean |
| --- | ---: | ---: | ---: |
| S1 | 80 | 82 | 81 |
| S2 | 94 | 96 | 95 |
| S3 | 100 | NA | 100 |

If each sample should have equal weight, the answer is 92.0. Pool the five readings and the answer changes to 90.4. Both figures can look reasonable. The software needs the rule about independent samples before it can check the result. All example data in this repository are synthetic.

## Approach

* Use GNU R 4.6.2 as the reference for compatibility tests and track the parts of the language still to port.
* Translate a bounded subset of R expressions into Rattle. Reject unsupported semantics explicitly.
* Keep chart requests declarative. A model can propose a plan, a person can inspect it, and deterministic code computes the numbers.
* Check numerical results, labels and geometry separately. A theorem about one formula does not cover a file reader, a browser or the scientific choice of analysis.

This is a research prototype. Full R compatibility and an end-to-end proof are open engineering goals. Do not use it to certify research results.

## Run the reference check

On Debian 13 x86-64 with the [reference dependencies](reference/README.md), run the following from the repository root.

```sh
make check
```

The command downloads and verifies a local GNU R 4.6.2 runtime, checks the worked example and compares 24 cases across two fresh R processes. It then checks that substituting 90.4% for 92.0% produces a failing result. Use `make check-offline` for later runs with cached archives.

See [the comparison format](reference/README.md#comparing-results) for testing another implementation. The [kernel tests](kernel/README.md) run separately with `make check-kernel` and require a recent Rust compiler.

## Check the Rattle proof

The [fixed study](examples/study/src/main.rt) uses the same three samples. It requires an exact numerator of 5520 and returns 92. The proof applies to the encoded readings and arithmetic. CSV parsing, the scientific choice of weights and rendered charts remain outside this proof.

Run `make check-proof` in a disposable x86-64 Linux environment with AVX2. It installs a checksum-pinned community build of Rattle, checks the program twice in fresh workspaces, compares the binaries and requires a failed proof when the expected return value changes to 93.

Read the [build requirements and trust assumptions](kernel/README.md) or inspect the [GitHub Actions results](https://github.com/oryxonchain/rattleR/actions/workflows/rattle.yml).
