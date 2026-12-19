# What the solver checks

This model covers one statistic, its one-decimal label and the length of a horizontal bar on a linear 0 to 150 percent scale with 300 drawing units. The output count is the number of independent samples.

Each of three samples must have an A reading. Its B reading may be missing. The six slots contain integers from 0 through 1500 representing tenths of a percentage point. In a B slot only, -1 means missing. These are deliberate bounds for this example. Other assays may have negative values or exceed this range.

## Two formulations

The reference uses exact rational arithmetic. Each sample has weight one third. Its reading is the mean of the available values for that sample. The implementation uses an integer sum S of six slots. When B is missing it adds A twice to give the single observation the same sample weight as the pair. This is a calculation device only. It does not add an observation to the reported count.

The exact percentage is S / 60. The label in tenths is S / 6 rounded to the nearest integer. The bar width is S / 30 rounded independently. Ties go to the even integer. The permitted errors are 0.05 percentage points and half a drawing unit, with the tie rule fixing the boundary.

## Reproduce

Run `z3 proof/flask-mean.smt2` from the repository root. Checked with Z3 4.13.3. For the universal checks a counterexample would give `sat`. The solver returned the following answers.

| Query | Question | Result |
| --- | --- | --- |
| 1 | Is the input domain inhabited? | sat |
| 2 | Can the integer sum disagree with the reference mean? | unsat |
| 3 | Can the label or width violate the rounding rule? | unsat |
| 4 | Can the label or width exceed the bounds? | unsat |
| 5 | Can the checker accept an invalid label, width or count? | unsat |
| 6 | Can the checker reject a valid triple? | unsat |
| 7 | Can the example accept 92.0%, width 184, n = 3? | sat |
| 8 | Can it accept 90.4%, width 181, n = 3? | unsat |

These results apply to the [SMT model](flask-mean.smt2). The [Rattle kernel](../kernel/README.md) has its own contracts and uses 1501 for a missing B because its inputs are unsigned. The solver does not check that translation, a file reader or rendered pixels. A different sampling plan requires a separate specification.

See the [Z3 guide to validity](https://microsoft.github.io/z3guide/docs/logic/propositional-logic/) for the logic of checking for counterexamples.
