# Scalar expressions

The command reads one UTF-8 program from standard input and prints its final numeric value. Each invocation starts with an empty set of variables. The evaluator never passes input to GNU R, a shell or a host language interpreter.

## Try it

With a recent Rust toolchain, Python 3.11+ and Make, run these commands from the repository root.

```sh
make check-cli
printf '%s\n' '2 + 3 * 4' | target/debug/rattleR
printf '%s\n' '-2^2' | target/debug/rattleR
printf '%s\n' 'abs(x = -7L)' | target/debug/rattleR --typed
target/debug/rattleR < examples/weights.R
```

The results are `14`, `-4`, an integer `7` and `92`. The optional `--typed` flag separates type and value with a tab. A final assignment also returns its value. The [sample script](../examples/weights.R) gives each of three samples the same weight.

For the native Rattle build, use the [Linux toolchain prerequisites](../kernel/README.md#run-the-proof) and run `make check-native`. This builds [the CLI](../native/BUILD.bazel) and runs the same [command-line tests](../tests/test_cli.py) against `bazel-bin/native/rattleR`. The first build needs network access to fetch the pinned dependencies. The Bazel option `checked=off` disables reuse of upstream proof bundles.

Both compilers consume the same [source](src/lib.rs). Rattle accepts `.rs` modules in its [Rust dialect](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/tests/dialect/README.md). Cargo provides a quick local build. The parser has no formal proof of equivalence to GNU R. A Rattle safety check and a comparison against specific expected values answer different questions.

## Supported syntax

| Form | Behavior |
| --- | --- |
| Numbers | Finite decimal doubles including `.5`, `1.` and `2.5e-1`. Whole digits followed by `L` produce an integer up to 2147483647. |
| Names | Start with an ASCII letter or a dot. Continue with ASCII letters, digits, dots or underscores. A dot followed by a digit starts a number. Reserved words and special argument names are excluded. |
| Assignment | A name followed by `<-` or `=` at the start of a statement. Variables can be reassigned. |
| Arithmetic | Parentheses, unary `+` and `-`, binary `+`, `-`, `*`, `/`, `^` and `**`. Power associates to the right and binds more tightly than a prefix sign. |
| Calls | `abs(x)`, `sqrt(x)` and `log(x, base)`. The default logarithm is natural. Exact argument names match first, then the remaining positional arguments. |
| Lines | `#` starts a comment. A newline or semicolon ends a complete statement. Inside parentheses or after an operator a newline continues the expression. |

Two integer operands retain integer type for addition, subtraction and multiplication. Division and powers produce doubles. `abs` retains the input type. A missing value, integer overflow or a non-finite result stops evaluation. Floating-point functions can differ in their last bits across platforms. The [grammar map](../map/scalars.tsv) distinguishes exercised forms from gaps.

## Errors and limits

```sh
printf '%s\n' 'x <- 2' '  mean(x)' | target/debug/rattleR
```

This exits with status 1, writes `line 2, column 3: unsupported function 'mean'` to standard error and leaves standard output empty. The CLI uses status 2 for usage or input stream errors. Script locations count lines and characters from one. A tab counts as one character. The tree stores half-open UTF-8 byte ranges.

The CLI reads at most 8,193 bytes to enforce an 8,192-byte input limit. The [lexer](src/lexer.rs) permits 1,024 tokens, including line breaks. The [parser](src/parser.rs) allows 64 active expression levels, counting the outermost expression. The [evaluator](src/eval.rs) walks nodes in creation order so a long left-associated sum requires no recursive evaluation.

Vectors, missing values, arbitrary function calls, files, indexing, control flow and packages are outside this subset. The input limits bound parser work. A public execution service would also need isolation and resource controls.
