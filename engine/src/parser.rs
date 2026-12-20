use crate::lexer::{lex, Kind, Token};
use crate::Type;
use crate::{
    Argument, Error, Expr, Function, Name, Node, NodeId, Operator, Program, Span, MAX_DEPTH,
};

pub fn parse(source: &str) -> Result<Program, Error> {
    let mut parser = Parser {
        source,
        tokens: lex(source)?,
        cursor: 0,
        nodes: Vec::new(),
    };
    let mut statements = Vec::new();
    parser.lines();
    while parser.current().kind != Kind::End {
        statements.push(parser.statement()?);
        let token = parser.current();
        match token.kind {
            Kind::Semi => {
                parser.take();
            }
            Kind::End | Kind::Newline => {}
            _ => return Err(token.error("expected an operator or statement separator")),
        }
        parser.lines();
    }
    if statements.is_empty() {
        return Err(parser.current().span.error("expected an expression"));
    }
    Ok(Program {
        nodes: parser.nodes,
        statements,
    })
}

struct Parser<'a> {
    source: &'a str,
    tokens: Vec<Token>,
    cursor: usize,
    nodes: Vec<Node>,
}

impl Parser<'_> {
    fn current(&self) -> Token {
        self.tokens[self.cursor]
    }

    fn take(&mut self) -> Token {
        let token = self.current();
        self.cursor += 1;
        token
    }

    fn lines(&mut self) {
        while self.current().kind == Kind::Newline {
            self.take();
        }
    }

    fn push(&mut self, expr: Expr, span: Span) -> NodeId {
        let index = self.nodes.len();
        self.nodes.push(Node { expr, span });
        index
    }

    fn name(&self, span: Span) -> Name {
        Name {
            text: self.source[span.start..span.end].to_owned(),
            span,
        }
    }

    fn statement(&mut self) -> Result<NodeId, Error> {
        if self.current().kind == Kind::Word
            && matches!(
                self.tokens[self.cursor + 1].kind,
                Kind::Assign | Kind::Equal
            )
        {
            let start = self.take().span;
            let name = self.name(start);
            let op = self.take().span;
            let value = self.expression(0, 0, false)?;
            let span = start.through(self.nodes[value].span);
            return Ok(self.push(Expr::Assign { name, op, value }, span));
        }
        self.expression(0, 0, false)
    }

    // At top level a newline may end a complete expression, but never
    // an unfinished operator. Inside parentheses it is whitespace.
    fn expression(&mut self, min: u8, depth: usize, nested: bool) -> Result<NodeId, Error> {
        self.lines();
        if depth >= MAX_DEPTH {
            return Err(self.current().span.error("nesting limit exceeded"));
        }
        let token = self.take();
        let start = token.span;
        let mut left = match token.kind {
            Kind::Numeric(n) => self.push(Expr::Literal(n), start),
            Kind::Word => {
                if nested {
                    self.lines();
                }
                let name = self.name(start);
                if self.current().kind == Kind::Left {
                    self.call(name, depth)?
                } else {
                    self.push(Expr::Variable(name), start)
                }
            }
            Kind::Left => {
                let child = self.expression(0, depth + 1, true)?;
                let end = self.close()?;
                self.push(Expr::Group(child), start.through(end))
            }
            Kind::Op(sign @ (Operator::Add | Operator::Subtract)) => {
                // Prefix signs bind less tightly than ^ and more tightly than *.
                let value = self.expression(5, depth + 1, nested)?;
                let span = start.through(self.nodes[value].span);
                self.push(
                    Expr::Unary {
                        negative: sign == Operator::Subtract,
                        op: start,
                        value,
                    },
                    span,
                )
            }
            _ => return Err(token.error("expected an expression")),
        };
        loop {
            if nested {
                self.lines();
            }
            let Kind::Op(operator) = self.current().kind else {
                break;
            };
            let (power, next) = match operator {
                Operator::Add | Operator::Subtract => (1, 2),
                Operator::Multiply | Operator::Divide => (3, 4),
                Operator::Power => (7, 7), // right associative
            };
            if power < min {
                break;
            }
            let op = self.take().span;
            let right = self.expression(next, depth + 1, nested)?;
            let span = start.through(self.nodes[right].span);
            left = self.push(
                Expr::Binary {
                    operator,
                    op,
                    left,
                    right,
                },
                span,
            );
        }
        Ok(left)
    }

    fn close(&mut self) -> Result<Span, Error> {
        if self.current().kind != Kind::Right {
            return Err(self.current().error("expected ')'"));
        }
        Ok(self.take().span)
    }

    fn tag(&mut self) -> Option<Name> {
        if self.current().kind != Kind::Word {
            return None;
        }
        let pos = self.cursor;
        let span = self.take().span;
        self.lines();
        if self.current().kind == Kind::Equal {
            self.take();
            Some(self.name(span))
        } else {
            self.cursor = pos;
            None
        }
    }

    fn call(&mut self, name: Name, depth: usize) -> Result<NodeId, Error> {
        let function = match name.text.as_str() {
            "abs" => Function::Abs,
            "sqrt" => Function::Sqrt,
            "log" => Function::Log,
            "c" => Function::Combine,
            "length" => Function::Length,
            "is.na" => Function::IsNa,
            "numeric" | "double" => Function::Initialize(Type::Double),
            "logical" => Function::Initialize(Type::Logical),
            "integer" => Function::Initialize(Type::Integer),
            "sum" => Function::Sum,
            "mean" => Function::Mean,
            "min" => Function::Min,
            "max" => Function::Max,
            _ => {
                return Err(name
                    .span
                    .error(&format!("unsupported function '{}'", name.text)))
            }
        };
        self.take(); // opening parenthesis
        let mut arguments = Vec::new();
        self.lines();
        if self.current().kind != Kind::Right {
            loop {
                self.lines();
                let start = self.current().span;
                let tag = self.tag();
                let value = self.expression(0, depth + 1, true)?;
                let span = start.through(self.nodes[value].span);
                arguments.push(Argument {
                    name: tag,
                    value,
                    span,
                });
                if self.current().kind != Kind::Comma {
                    break;
                }
                self.take();
            }
        }
        let span = name.span.through(self.close()?);
        Ok(self.push(
            Expr::Call {
                function,
                callee: name.span,
                arguments,
            },
            span,
        ))
    }
}
