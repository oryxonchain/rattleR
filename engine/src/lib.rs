//! Bounded numeric R expressions. The same sources build with Rattle and rustc.
mod arithmetic;
mod eval;
mod extended;
mod format;
mod lexer;
mod parser;
mod reduce;
mod vector;

pub use parser::parse;
pub use vector::{Cell, Evaluation, Type, Vector, MAX_ELEMENTS};

pub const MAX_BYTES: usize = 8192;
pub const MAX_TOKENS: usize = 1024;
pub const MAX_DEPTH: usize = 64;

/// Half-open UTF-8 byte offsets in the original source.
#[derive(Debug, Copy, Clone, PartialEq, Eq)]
pub struct Span {
    pub start: usize,
    pub end: usize,
}

impl Span {
    fn through(self, last: Span) -> Span {
        Span {
            start: self.start,
            end: last.end,
        }
    }

    /// One-based line and character column. A CRLF is one newline.
    pub fn location(self, source: &str) -> (usize, usize) {
        let (mut line, mut column) = (1, 1);
        let mut cr = false;
        for (index, ch) in source.char_indices() {
            if index >= self.start {
                break;
            }
            if ch == '\r' || (ch == '\n' && !cr) {
                line += 1;
                column = 1;
            } else if ch != '\n' {
                column += 1;
            }
            cr = ch == '\r';
        }
        (line, column)
    }

    fn error(self, message: &str) -> Error {
        Error {
            span: self,
            message: message.to_owned(),
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Error {
    pub span: Span,
    pub message: String,
}

#[derive(Debug, Copy, Clone, PartialEq)]
pub enum Number {
    Integer(i32),
    Double(f64),
    Logical(bool),
    Missing(Type),
    Null,
}

#[derive(Debug, Copy, Clone, PartialEq, Eq)]
pub enum Operator {
    Add,
    Subtract,
    Multiply,
    Divide,
    Power,
}

#[derive(Debug, Copy, Clone, PartialEq, Eq)]
pub enum Function {
    Abs,
    Sqrt,
    Log,
    Combine,
    Length,
    IsNa,
    Initialize(Type),
    Sum,
    Mean,
    Min,
    Max,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Name {
    pub text: String,
    pub span: Span,
}

pub type NodeId = usize;

#[derive(Debug)]
pub struct Argument {
    pub name: Option<Name>,
    pub value: NodeId,
    pub span: Span,
}

#[derive(Debug)]
pub enum Expr {
    Literal(Number),
    Variable(Name),
    Group(NodeId),
    Unary {
        negative: bool,
        op: Span,
        value: NodeId,
    },
    Binary {
        operator: Operator,
        op: Span,
        left: NodeId,
        right: NodeId,
    },
    Call {
        function: Function,
        callee: Span,
        arguments: Vec<Argument>,
    },
    Assign {
        name: Name,
        op: Span,
        value: NodeId,
    },
}

#[derive(Debug)]
pub struct Node {
    pub expr: Expr,
    pub span: Span,
}

/// Children precede their parents, so even a long left-associated sum
/// can be evaluated and dropped without recursive tree walks.
#[derive(Debug)]
pub struct Program {
    nodes: Vec<Node>,
    statements: Vec<NodeId>,
}

impl Program {
    pub fn nodes(&self) -> &[Node] {
        &self.nodes
    }
    pub fn statements(&self) -> &[NodeId] {
        &self.statements
    }
}
