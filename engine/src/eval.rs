use crate::{Argument, Error, Expr, Function, Number, Operator, Program, Span};
use std::collections::BTreeMap;

impl Number {
    fn double(self) -> f64 {
        match self {
            Self::Double(n) => n,
            Self::Integer(n) => n as f64,
        }
    }

    fn finite(value: f64, at: Span) -> Result<Self, Error> {
        if value.is_finite() {
            Ok(Self::Double(value))
        } else {
            Err(at.error("non-finite result is unsupported"))
        }
    }

    fn negate(self) -> Self {
        // The parser and arithmetic exclude i32::MIN, reserved by R for NA.
        match self {
            Self::Integer(x) => Self::Integer(-x),
            Self::Double(x) => Self::Double(-x),
        }
    }

    fn binary(self, op: Operator, rhs: Self, at: Span) -> Result<Self, Error> {
        if let (Self::Integer(a), Self::Integer(b)) = (self, rhs) {
            let n = match op {
                Operator::Add => a.checked_add(b),
                Operator::Subtract => a.checked_sub(b),
                Operator::Multiply => a.checked_mul(b),
                Operator::Divide | Operator::Power => return self.floating(op, rhs, at),
            };
            return match n {
                Some(x) if x != i32::MIN => Ok(Self::Integer(x)),
                _ => Err(at.error("integer overflow would produce NA")),
            };
        }
        self.floating(op, rhs, at)
    }

    fn floating(self, op: Operator, rhs: Self, at: Span) -> Result<Self, Error> {
        let (a, b) = (self.double(), rhs.double());
        let result = match op {
            Operator::Add => a + b,
            Operator::Subtract => a - b,
            Operator::Multiply => a * b,
            Operator::Divide => a / b,
            Operator::Power => a.powf(b),
        };
        Self::finite(result, at)
    }
}

fn call(
    function: Function,
    at: Span,
    args: &[Argument],
    values: &[Number],
) -> Result<Number, Error> {
    // R matches exact names before it assigns the remaining positional arguments.
    let mut x = None;
    let mut base = None;
    for arg in args {
        if let Some(name) = &arg.name {
            let slot = match name.text.as_str() {
                "x" => &mut x,
                "base" if function == Function::Log => &mut base,
                _ => return Err(name.span.error("unknown argument name")),
            };
            if slot.is_some() {
                return Err(name.span.error("duplicate argument"));
            }
            *slot = Some(values[arg.value]);
        }
    }
    for arg in args {
        if arg.name.is_some() {
            continue;
        }
        if x.is_none() {
            x = Some(values[arg.value]);
        } else if function == Function::Log && base.is_none() {
            base = Some(values[arg.value]);
        } else {
            return Err(arg.span.error("too many arguments"));
        }
    }
    let Some(x) = x else {
        return Err(at.error("missing argument x"));
    };
    match function {
        Function::Abs => Ok(match x {
            Number::Integer(n) => Number::Integer(n.abs()),
            Number::Double(n) => Number::Double(n.abs()),
        }),
        Function::Sqrt => Number::finite(x.double().sqrt(), at),
        Function::Log => {
            let n = x.double();
            let result = match base {
                None => n.ln(),
                Some(b) if b.double() == 2.0 => n.log2(),
                Some(b) if b.double() == 10.0 => n.log10(),
                Some(b) => n.log(b.double()),
            };
            Number::finite(result, at)
        }
    }
}

impl Program {
    /// Start with an empty environment and expose only the final result.
    pub fn evaluate(&self) -> Result<Number, Error> {
        let mut bindings: BTreeMap<&str, Number> = BTreeMap::new();
        let mut values: Vec<Number> = Vec::with_capacity(self.nodes.len());
        for node in &self.nodes {
            let value = match &node.expr {
                Expr::Literal(x) => *x,
                Expr::Group(i) => values[*i],
                Expr::Variable(name) => match bindings.get(name.text.as_str()) {
                    Some(x) => *x,
                    None => return Err(name.span.error("unknown name")),
                },
                Expr::Unary {
                    negative, value, ..
                } => {
                    let n = values[*value];
                    if *negative {
                        n.negate()
                    } else {
                        n
                    }
                }
                Expr::Binary {
                    operator,
                    op,
                    left,
                    right,
                } => values[*left].binary(*operator, values[*right], *op)?,
                Expr::Call {
                    function,
                    callee,
                    arguments,
                } => call(*function, *callee, arguments, &values)?,
                Expr::Assign { name, value, .. } => {
                    bindings.insert(name.text.as_str(), values[*value]);
                    values[*value]
                }
            };
            values.push(value);
        }
        // Only the parser constructs Program and it rejects empty programs.
        Ok(values[values.len() - 1])
    }
}
