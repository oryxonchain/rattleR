use crate::{Error, Number, Span};

pub const MAX_ELEMENTS: usize = 4096;
pub(crate) const MAX_NAME_BYTES: usize = 32768;

// Order is the promotion order. Within a vector the type applies to every
// element, including an empty vector and one containing only missing entries.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub enum Type {
    Null,
    Logical,
    Integer,
    Double,
}

impl Type {
    pub fn label(self) -> &'static str {
        match self {
            Self::Null => "NULL",
            Self::Logical => "logical",
            Self::Integer => "integer",
            Self::Double => "double",
        }
    }
}

/// None is R's typed NA. Some(NaN) remains distinct. All R integers fit
/// exactly in binary64 and are range checked before becoming integer cells.
pub type Cell = Option<f64>;

pub(crate) fn missing(cell: Cell) -> bool {
    match cell {
        None => true,
        Some(n) => n.is_nan(),
    }
}

#[derive(Debug, Clone)]
pub struct Vector {
    pub(crate) kind: Type,
    pub(crate) cells: Vec<Cell>,
    pub(crate) names: Option<Vec<String>>,
}

#[derive(Debug)]
pub struct Evaluation {
    pub value: Vector,
    pub warnings: Vec<&'static str>,
}

impl Vector {
    pub fn kind(&self) -> Type {
        self.kind
    }
    pub fn cells(&self) -> &[Cell] {
        &self.cells
    }
    pub fn names(&self) -> Option<&[String]> {
        self.names.as_deref()
    }

    pub(crate) fn scalar(kind: Type, value: Cell) -> Self {
        Self {
            kind,
            cells: vec![value],
            names: None,
        }
    }

    pub(crate) fn empty(kind: Type) -> Self {
        Self {
            kind,
            cells: Vec::new(),
            names: None,
        }
    }

    pub(crate) fn literal(number: Number) -> Self {
        match number {
            Number::Integer(n) => Self::scalar(Type::Integer, Some(n as f64)),
            Number::Double(n) => Self::scalar(Type::Double, Some(n)),
            Number::Logical(b) => Self::scalar(Type::Logical, Some(if b { 1.0 } else { 0.0 })),
            Number::Missing(kind) => Self::scalar(kind, None),
            Number::Null => Self::empty(Type::Null),
        }
    }

    pub(crate) fn name_bytes(&self) -> usize {
        match &self.names {
            None => 0,
            Some(names) => names.iter().map(|name| name.len()).sum(),
        }
    }

    pub(crate) fn concatenate(args: &[(Option<&str>, &Self)], at: Span) -> Result<Self, Error> {
        let mut out = Self::empty(Type::Null);
        let named = args
            .iter()
            .any(|(tag, x)| tag.is_some() || x.names.is_some());
        let mut names = Vec::new();
        let mut bytes = 0;
        for &(tag, x) in args {
            if out.cells.len() + x.cells.len() > MAX_ELEMENTS {
                return Err(at.error("vector length limit exceeded"));
            }
            out.kind = out.kind.max(x.kind);
            out.cells.extend_from_slice(&x.cells);
            if !named {
                continue;
            }
            for i in 0..x.cells.len() {
                let inner = match &x.names {
                    Some(n) => n[i].as_str(),
                    None => "",
                };
                let name = match tag {
                    None => inner.to_owned(),
                    Some(prefix) if !inner.is_empty() => format!("{}.{}", prefix, inner),
                    Some(prefix) if x.cells.len() == 1 => prefix.to_owned(),
                    Some(prefix) => format!("{}{}", prefix, i + 1),
                };
                bytes += name.len();
                if bytes > MAX_NAME_BYTES {
                    return Err(at.error("vector name limit exceeded"));
                }
                names.push(name);
            }
        }
        if !names.is_empty() {
            out.names = Some(names);
        }
        Ok(out)
    }
}
