use crate::vector::missing;
use crate::{Cell, Error, Function, Operator, Span, Type, Vector};

const RECYCLE: &str = "longer object length is not a multiple of shorter object length";
const OVERFLOW: &str = "NAs produced by integer overflow";
const DOMAIN: &str = "NaNs produced";

impl Vector {
    pub(crate) fn signed(&self, negative: bool, at: Span) -> Result<Self, Error> {
        if self.kind == Type::Null {
            return Err(at.error("invalid argument to unary operator"));
        }
        let mut out = self.clone();
        out.kind = out.kind.max(Type::Integer);
        if negative {
            for cell in &mut out.cells {
                *cell = cell.map(|x| {
                    if x == 0.0 && out.kind == Type::Integer {
                        0.0
                    } else {
                        -x
                    }
                });
            }
        }
        Ok(out)
    }

    pub(crate) fn map_function(
        &self,
        f: Function,
        at: Span,
        warnings: &mut Vec<&'static str>,
    ) -> Result<Self, Error> {
        if f != Function::IsNa && self.kind == Type::Null {
            return Err(at.error("non-numeric argument to mathematical function"));
        }
        let mut out = self.clone();
        out.kind = match f {
            Function::IsNa => Type::Logical,
            Function::Abs => self.kind.max(Type::Integer),
            _ => Type::Double,
        };
        let mut invalid = false;
        for cell in &mut out.cells {
            if f == Function::IsNa {
                *cell = Some(if missing(*cell) { 1.0 } else { 0.0 });
            } else if let Some(x) = *cell {
                let value = match f {
                    Function::Abs => x.abs(),
                    Function::Sqrt => x.sqrt(),
                    Function::Log => x.ln(),
                    _ => return Err(at.error("unsupported unary call")),
                };
                invalid |= value.is_nan() && !x.is_nan();
                *cell = Some(value);
            }
        }
        if invalid {
            warnings.push(DOMAIN);
        }
        Ok(out)
    }

    fn pairwise<F>(&self, rhs: &Self, kind: Type, mut apply: F) -> Self
    where
        F: FnMut(Cell, Cell) -> Cell,
    {
        let (a, b) = (self.cells.len(), rhs.cells.len());
        if a == 0 || b == 0 {
            return Self::empty(kind);
        }
        let n = a.max(b);
        let names = if a == n && self.names.is_some() {
            self.names.clone()
        } else if b == n {
            rhs.names.clone()
        } else {
            None
        };
        let mut cells = Vec::with_capacity(n);
        for i in 0..n {
            cells.push(apply(self.cells[i % a], rhs.cells[i % b]));
        }
        Self { kind, cells, names }
    }

    pub(crate) fn binary(
        &self,
        op: Operator,
        rhs: &Self,
        warnings: &mut Vec<&'static str>,
    ) -> Self {
        let (a, b) = (self.cells.len(), rhs.cells.len());
        if a.min(b) != 0 && a.max(b) % a.min(b) != 0 {
            warnings.push(RECYCLE);
        }
        let kind = match op {
            Operator::Divide | Operator::Power => Type::Double,
            _ => self.kind.max(rhs.kind).max(Type::Integer),
        };
        // NA and NaN are both missing. Their distinct payloads survive
        // differently on the pinned x86-64 build's scalar and recycled paths.
        // Select them explicitly so another backend cannot change the result.
        let integer_operand = self.kind == Type::Integer || rhs.kind == Type::Integer;
        let plain_scalars = a == 1 && b == 1 && self.names.is_none() && rhs.names.is_none();
        let prefer_right = match op {
            Operator::Power => true,
            Operator::Add | Operator::Multiply if integer_operand => plain_scalars,
            Operator::Add | Operator::Multiply => a != b && b > 1,
            _ => false,
        };
        let mut overflow = false;
        let out = self.pairwise(rhs, kind, |left, right| {
            // These two identities hold even when the other operand is NA.
            if op == Operator::Power && (left == Some(1.0) || right == Some(0.0)) {
                return Some(1.0);
            }
            if prefer_right && missing(left) && missing(right) {
                return right;
            }
            let x = left?;
            if x.is_nan() {
                return Some(x);
            }
            let y = right?;
            let result = match op {
                Operator::Add => x + y,
                Operator::Subtract => x - y,
                Operator::Multiply => x * y,
                Operator::Divide => x / y,
                Operator::Power => power(x, y),
            };
            if kind == Type::Integer {
                // In-range integer results are exact. Larger products may be
                // rounded but cannot round back into the signed 32-bit range.
                if result.abs() > i32::MAX as f64 {
                    overflow = true;
                    return None;
                }
                if result == 0.0 {
                    return Some(0.0);
                }
            }
            Some(result)
        });
        if overflow {
            warnings.push(OVERFLOW);
        }
        out
    }

    pub(crate) fn logarithm(&self, base: &Self, warnings: &mut Vec<&'static str>) -> Self {
        let mut invalid = false;
        let out = self.pairwise(base, Type::Double, |left, right| {
            let (x, b) = (left?, right?);
            let value = if b == 2.0 {
                x.log2()
            } else if b == 10.0 {
                x.log10()
            } else {
                x.ln() / b.ln()
            };
            invalid |= value.is_nan() && !x.is_nan() && !b.is_nan();
            Some(value)
        });
        if invalid {
            warnings.push(DOMAIN);
        }
        out
    }
}

fn power(x: f64, y: f64) -> f64 {
    if y.is_nan() {
        return y;
    }
    if x == 0.0 {
        return if y > 0.0 { 0.0 } else { f64::INFINITY };
    }
    if x == f64::NEG_INFINITY {
        if !y.is_finite() || y != y.floor() {
            return f64::NAN;
        }
        if y < 0.0 {
            return 0.0;
        }
        return if y % 2.0 == 0.0 {
            f64::INFINITY
        } else {
            f64::NEG_INFINITY
        };
    }
    if x < 0.0 && y.is_infinite() {
        return f64::NAN;
    }
    if y == 2.0 {
        return x * x;
    }
    x.powf(y)
}
