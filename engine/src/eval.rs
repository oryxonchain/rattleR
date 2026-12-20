use crate::{
    Argument, Error, Evaluation, Expr, Function, Program, Span, Type, Vector, MAX_ELEMENTS,
};
use std::collections::BTreeMap;

const MAX_TOTAL_ELEMENTS: usize = 65536;
const MAX_TOTAL_NAME_BYTES: usize = 262144;

fn summary(
    f: Function,
    at: Span,
    args: &[Argument],
    values: &[Vector],
    warnings: &mut Vec<&'static str>,
) -> Result<Vector, Error> {
    let mut inputs = Vec::new();
    let mut remove = None;
    for arg in args {
        let v = &values[arg.value];
        let tag = arg.name.as_ref().map(|name| name.text.as_str());
        if tag == Some("na.rm") {
            if remove.is_some() {
                return Err(arg.span.error("duplicate argument"));
            }
            if v.kind != Type::Logical || v.cells.len() != 1 || v.cells[0].is_none() {
                return Err(arg.span.error("na.rm must be TRUE or FALSE"));
            }
            remove = Some(v.cells[0] == Some(1.0));
        } else {
            if f == Function::Mean {
                if tag.is_some() && tag != Some("x") {
                    return Err(arg.span.error("unknown argument name"));
                }
                if !inputs.is_empty() {
                    return Err(arg.span.error("mean requires one input vector"));
                }
            }
            inputs.push(v);
        }
    }
    if f == Function::Mean && inputs.is_empty() {
        return Err(at.error("missing argument x"));
    }
    Ok(crate::reduce::reduce(
        f,
        &inputs,
        remove.unwrap_or(false),
        warnings,
    ))
}

fn call(
    f: Function,
    at: Span,
    args: &[Argument],
    values: &[Vector],
    warnings: &mut Vec<&'static str>,
) -> Result<Vector, Error> {
    if f == Function::Combine {
        let mut items = Vec::new();
        for arg in args {
            let tag = arg.name.as_ref().map(|name| name.text.as_str());
            if matches!(tag, Some("recursive" | "use.names")) {
                return Err(arg.span.error("unsupported c option"));
            }
            items.push((tag, &values[arg.value]));
        }
        return Vector::concatenate(&items, at);
    }
    if matches!(
        f,
        Function::Mean | Function::Sum | Function::Min | Function::Max
    ) {
        return summary(f, at, args, values, warnings);
    }

    // Exact names are matched before positional arguments.
    let first_name = if matches!(f, Function::Initialize(_)) {
        "length"
    } else {
        "x"
    };
    let mut x = None;
    let mut base = None;
    for arg in args {
        if let Some(name) = &arg.name {
            let slot = if name.text == first_name {
                &mut x
            } else if name.text == "base" && f == Function::Log {
                &mut base
            } else {
                return Err(name.span.error("unknown argument name"));
            };
            if slot.is_some() {
                return Err(name.span.error("duplicate argument"));
            }
            *slot = Some(&values[arg.value]);
        }
    }
    for arg in args {
        if arg.name.is_some() {
            continue;
        }
        if x.is_none() {
            x = Some(&values[arg.value]);
        } else if f == Function::Log && base.is_none() {
            base = Some(&values[arg.value]);
        } else {
            return Err(arg.span.error("too many arguments"));
        }
    }
    if let Function::Initialize(kind) = f {
        let length = match x {
            None => 0,
            Some(v) => match v.cells.as_slice() {
                [Some(n)]
                    if v.kind != Type::Logical && n.is_finite() && *n >= 0.0 && *n == n.floor() =>
                {
                    *n as usize
                }
                _ => return Err(at.error("expected a nonnegative whole length")),
            },
        };
        if length > MAX_ELEMENTS {
            return Err(at.error("vector length limit exceeded"));
        }
        return Ok(Vector {
            kind,
            cells: vec![Some(0.0); length],
            names: None,
        });
    }
    let Some(x) = x else {
        return Err(at.error("missing argument x"));
    };
    if let Some(b) = base {
        if x.kind == Type::Null || b.kind == Type::Null {
            return Err(at.error("non-numeric argument to mathematical function"));
        }
        return Ok(x.logarithm(b, warnings));
    }
    if f == Function::Length {
        return Ok(Vector::scalar(Type::Integer, Some(x.cells.len() as f64)));
    }
    x.map_function(f, at, warnings)
}

impl Program {
    /// Start with an empty environment. A failed statement discards all output.
    pub fn evaluate(&self) -> Result<Evaluation, Error> {
        let mut bindings: BTreeMap<&str, usize> = BTreeMap::new();
        let mut values: Vec<Vector> = Vec::with_capacity(self.nodes.len());
        let mut warnings = Vec::new();
        let (mut elements, mut name_bytes) = (0, 0);
        for node in &self.nodes {
            let value = match &node.expr {
                Expr::Literal(n) => Vector::literal(*n),
                Expr::Group(i) => values[*i].clone(),
                Expr::Variable(name) => match bindings.get(name.text.as_str()) {
                    Some(i) => values[*i].clone(),
                    None => return Err(name.span.error("unknown name")),
                },
                Expr::Unary {
                    negative,
                    op,
                    value,
                } => values[*value].signed(*negative, *op)?,
                Expr::Binary {
                    operator,
                    left,
                    right,
                    ..
                } => values[*left].binary(*operator, &values[*right], &mut warnings),
                Expr::Call {
                    function,
                    callee,
                    arguments,
                } => call(*function, *callee, arguments, &values, &mut warnings)?,
                Expr::Assign { name, value, .. } => {
                    bindings.insert(name.text.as_str(), *value);
                    values[*value].clone()
                }
            };
            elements += value.cells.len();
            name_bytes += value.name_bytes();
            if elements > MAX_TOTAL_ELEMENTS || name_bytes > MAX_TOTAL_NAME_BYTES {
                return Err(node.span.error("evaluation storage limit exceeded"));
            }
            values.push(value);
        }
        // Programs are nonempty and each parent follows its children.
        Ok(Evaluation {
            value: values.pop().unwrap(),
            warnings,
        })
    }
}
