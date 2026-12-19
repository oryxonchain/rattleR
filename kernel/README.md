# Independent sample arithmetic

The [study program](../examples/study/src/main.rt) calls the [Rattle library](src/lib.rt) on the three synthetic rows of [replicates.csv](../examples/replicates.csv). It reports the whole percentage in its Linux exit status. A successful run of this specific program returns **92**. The test driver translates that expected result to a successful test exit of zero.

## What the contract says

Each reading is an integer number of tenths of a percentage point from 0 to 1500. A row requires A. A value of 1501 in B encodes a missing measurement. The [specification](specs/Lib.antt) assigns each row twice its mean, either A + B or A + A if B is missing. This gives each independent sample equal weight.

The six values in the program are 800, 820, 940, 960, 1000 and 1501. The three contributions sum to 1620 + 1900 + 2000 = 5520. Dividing by 60 gives exactly 92. The denominator accounts for the doubled means, three independent samples and ten tenths per percentage point. The program requires the numerator to be 5520 before division, so integer truncation cannot hide a fractional error in this example.

The kernel contracts also bound the label and bar width and their rounding errors. The [Rust projection](../tools/test_kernel.py) tests the executable expressions, including ties to even. The [SMT model](../proof/README.md) uses a separate representation of missing B.

## Run the proof

Use a disposable x86-64 Linux environment with AVX2, Python 3.11 or later, Git, curl, gcc, make and the usual GNU command line tools. Use a host with 16 GiB of RAM and 10 GB of free disk for the program build. The first build needs network access. Run from the repository root.

```sh
make check-proof
```

The driver creates separate temporary workspaces for two builds and a negative control. It requests fresh logic and library proofs from Bazel, checks the proof actions and any declared axioms, executes the program, and compares the two executable hashes. The negative control changes only the expected result from 92 to 93. It must leave the return goal unresolved and produce no executable. A dependency failure, a syntax error or an out-of-memory kill fails the test.

Inspect the local logs and results in `build/proof/{valid,repeat,wrong}/`. Each result records elapsed build time and the peak sum of resident memory across the build process tree, sampled every half second. Shared pages may be counted more than once. Timing excludes initial installation of the toolchain.

The [Rattle study workflow](../.github/workflows/rattle.yml) runs each case on a separate clean Linux runner. A fourth job uses `cmp` to compare both verified executables byte for byte. Each job retains its build log and summary for 14 days. Only valid builds include the Linux binary. The expected failure has a null axiom field because it has no verdict.

## Toolchain and assumptions

The [installer](../tools/rattle_toolchain.py) pins [Anthropic's source](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56), Bazel 9.3.1 and the bootstrap Rust nightly from 2026-08-15. It checks the download and executable hashes. The default compiler is an **unofficial prebuilt binary** from [rattle-automata](https://github.com/aarondcarr/rattle-automata/releases/tag/build-3237c1496). Its SHA-256 matches the separate [rattleup build](https://github.com/mikamika06/rattleup/releases/tag/rattle-3237c1496). The driver consumes no prebuilt library proofs.

To build the compiler yourself, use the [upstream prerequisites](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source) in a fresh checkout and run these commands before the test.

```sh
git clone https://github.com/anthropics/rattle.git third_party/rattle
git -C third_party/rattle checkout --detach 3237c1496bb7566637d2bacf51c67d8c984d4e56
(cd third_party/rattle/antt && rustup target add x86_64-unknown-linux-musl)
(cd third_party/rattle/rattle && ./bootstrap.sh)
make check-proof
```

A matching hash only establishes which executable ran. The [Rattle trust model](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) includes the compiler executable, the front end, AnTT and assumptions about the processor and Linux. Resource exhaustion can still interrupt a program. The upstream core library excludes some modules from proof. Rattle checks the portion reached by the program in its final verdict.

The study has fixed inputs. A regression test checks their encoding against the CSV. The proof does not cover parsing files, arbitrary R expressions, the choice of sampling plan, chart rendering or the truth of the source data.
