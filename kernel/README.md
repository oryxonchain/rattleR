# First Rattle contract targets

The functions in [src/lib.rt](src/lib.rt) use the native Rattle contract language. Their validation is pending a proof-enabled Rattle build. The numeric sentinel for missing B is 1501 here and -1 in the standalone SMT model. Neither is a real reading. Input validation must happen before a call.

`python3 tools/test_kernel.py` removes only annotation lines and tests the remaining function bodies using rustc. The test covers every pair for one sample, every possible numerator for the rounders and a full three-sample example. It does not check the AnTT annotations.

To attempt the actual proof, use x86-64 Linux with AVX2 and the [upstream build prerequisites](https://github.com/anthropics/rattle/blob/main/rattle/README.md). From this repository:

```sh
git clone https://github.com/anthropics/rattle.git third_party/rattle
git -C third_party/rattle checkout 3237c1496bb7566637d2bacf51c67d8c984d4e56
(cd third_party/rattle/antt && rustup target add x86_64-unknown-linux-musl)
(cd third_party/rattle/rattle && ./bootstrap.sh)
bazel build //kernel:flask
```

The provided auto tactic is a starting point. Inspect any remaining proof obligations. The numerator contract currently covers its bound. The rounding contracts cover bounds and half-unit error. Connecting the full equality, tie behavior, missing-value encoding and chart output to a whole-program theorem remains open. No unproved build counts as verification.
