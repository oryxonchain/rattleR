//! Reductions run over the observed elements, without recycling arguments.
use crate::extended::Extended;
use crate::vector::missing;
use crate::{Cell, Function, Type, Vector};

fn mean(values: &[f64], kind: Type) -> f64 {
    let count = values.len();
    if count == 0 {
        return f64::NAN;
    }
    let total = values
        .iter()
        .fold(Extended::ZERO, |s, &x| s.add(Extended::finite(x)));
    if kind != Type::Double {
        return total.divide(count).as_double();
    }

    // Match the two-pass correction in the pinned GNU R build. If the total
    // would overflow a double, scale the contributions before adding them.
    let scaled = !total.as_double().is_finite();
    let estimate = if scaled {
        values.iter().fold(Extended::ZERO, |s, &x| {
            s.add(Extended::finite(x / count as f64))
        })
    } else {
        total.divide(count)
    };
    if !estimate.as_double().is_finite() {
        return estimate.as_double();
    }
    let mut correction = Extended::ZERO;
    for &x in values {
        let delta = Extended::finite(x).add(estimate.negative());
        correction = correction.add(if scaled { delta.divide(count) } else { delta });
    }
    estimate
        .add(if scaled {
            correction
        } else {
            correction.divide(count)
        })
        .as_double()
}

// GNU R rounds each vector's extended sum to binary64 before combining
// separate arguments. A single concatenated vector can give a different sum.
fn subtotal(x: &Vector, remove: bool) -> Cell {
    let mut finite = Extended::ZERO;
    let mut infinity = 0.0;
    for &cell in &x.cells {
        if remove && missing(cell) {
            continue;
        }
        let n = cell?;
        if n.is_nan() || (n.is_infinite() && infinity == -n) {
            return Some(f64::NAN);
        }
        if n.is_infinite() {
            infinity = n;
        } else {
            finite = finite.add(Extended::finite(n));
        }
    }
    Some(if infinity == 0.0 {
        finite.as_double()
    } else {
        infinity
    })
}

fn sum(inputs: &[&Vector], remove: bool) -> Vector {
    let mut kind = Type::Integer;
    for x in inputs {
        kind = kind.max(x.kind);
    }
    let mut result: Cell = Some(0.0);
    for x in inputs {
        let part = subtotal(x, remove);
        if part.is_none() && x.kind != Type::Double {
            // Integer and logical NA terminate the sum, even after a NaN.
            return Vector::scalar(kind, None);
        }
        if let Some(n) = result {
            if !n.is_nan() {
                result = part.map(|v| n + v);
                if let Some(total) = result {
                    if total.abs() > i32::MAX as f64 {
                        kind = Type::Double;
                    }
                }
            }
        }
    }
    Vector::scalar(kind, result)
}

pub(super) fn reduce(
    f: Function,
    inputs: &[&Vector],
    remove: bool,
    warnings: &mut Vec<&'static str>,
) -> Vector {
    if f == Function::Sum {
        return sum(inputs, remove);
    }
    let mut kind = Type::Integer;
    let mut finite = Vec::new();
    let mut absent: Option<Cell> = None;
    let mut pos_inf = false;
    let mut neg_inf = false;
    for x in inputs {
        kind = kind.max(x.kind);
        if f == Function::Mean && x.kind == Type::Null {
            warnings.push("argument is not numeric or logical: returning NA");
            return Vector::scalar(Type::Double, None);
        }
        for &cell in &x.cells {
            if missing(cell) {
                if !remove && (absent.is_none() || cell.is_none()) {
                    absent = Some(cell);
                }
            } else if let Some(n) = cell {
                if n == f64::INFINITY {
                    pos_inf = true;
                } else if n == f64::NEG_INFINITY {
                    neg_inf = true;
                } else {
                    finite.push(n);
                }
            }
        }
    }
    let output = if f == Function::Mean {
        Type::Double
    } else {
        kind
    };
    if let Some(cell) = absent {
        return Vector::scalar(output, cell);
    }
    if matches!(f, Function::Min | Function::Max) {
        if finite.is_empty() && !pos_inf && !neg_inf {
            let (value, warning) = if f == Function::Min {
                (
                    f64::INFINITY,
                    "no non-missing arguments to min; returning Inf",
                )
            } else {
                (
                    f64::NEG_INFINITY,
                    "no non-missing arguments to max; returning -Inf",
                )
            };
            warnings.push(warning);
            return Vector::scalar(Type::Double, Some(value));
        }
        if pos_inf {
            finite.push(f64::INFINITY);
        }
        if neg_inf {
            finite.push(f64::NEG_INFINITY);
        }
        let mut extreme = finite[0];
        for &n in &finite {
            if (f == Function::Min && n < extreme) || (f == Function::Max && n > extreme) {
                extreme = n;
            }
        }
        return Vector::scalar(kind, Some(extreme));
    }
    let value = if pos_inf && neg_inf {
        f64::NAN
    } else if pos_inf {
        f64::INFINITY
    } else if neg_inf {
        f64::NEG_INFINITY
    } else {
        mean(&finite, kind)
    };
    Vector::scalar(Type::Double, Some(value))
}
