use crate::{Error, Number, Operator, Span, Type, MAX_BYTES, MAX_TOKENS};

#[derive(Debug, Copy, Clone, PartialEq)]
pub(super) enum Kind {
    Invalid(&'static str),
    Numeric(Number),
    Word,
    Op(Operator),
    Left,
    Right,
    Comma,
    Assign,
    Equal,
    Newline,
    Semi,
    End,
}

#[derive(Debug, Copy, Clone)]
pub(super) struct Token {
    pub kind: Kind,
    pub span: Span,
}

impl Token {
    // Defer errors in arguments until the parser has checked the callee.
    pub fn error(self, expected: &str) -> Error {
        match self.kind {
            Kind::Invalid(reason) => self.span.error(reason),
            _ => self.span.error(expected),
        }
    }
}

fn digits(bytes: &[u8], mut i: usize) -> usize {
    while i < bytes.len() && bytes[i].is_ascii_digit() {
        i += 1;
    }
    i
}

fn numeric(source: &str, start: usize) -> Result<(Number, usize), Error> {
    let bytes = source.as_bytes();
    let mut end = digits(bytes, start);
    if bytes.get(end) == Some(&b'.') {
        end = digits(bytes, end + 1);
    }
    if matches!(bytes.get(end), Some(b'e' | b'E')) {
        let exponent = end;
        end += 1;
        if matches!(bytes.get(end), Some(b'+' | b'-')) {
            end += 1;
        }
        let last = digits(bytes, end);
        if last == end {
            return Err(Span {
                start: exponent,
                end,
            }
            .error("expected exponent digits"));
        }
        end = last;
    }
    let text = &source[start..end];
    let span = Span { start, end };
    if bytes.get(end) == Some(&b'L') {
        let integer = text
            .parse::<i32>()
            .map_err(|_| span.error("expected whole digits in range before L"))?;
        return Ok((Number::Integer(integer), end + 1));
    }
    let value = text
        .parse::<f64>()
        .map_err(|_| span.error("invalid decimal literal"))?;
    if !value.is_finite() {
        return Err(span.error("numeric literal out of range"));
    }
    Ok((Number::Double(value), end))
}

pub(super) fn lex(source: &str) -> Result<Vec<Token>, Error> {
    if source.len() > MAX_BYTES {
        let mut start = MAX_BYTES;
        while !source.is_char_boundary(start) {
            start -= 1;
        }
        return Err(Span { start, end: start }.error("input exceeds byte limit"));
    }
    let bytes = source.as_bytes();
    let mut tokens = Vec::new();
    let mut i = 0;
    while i < bytes.len() {
        let start = i;
        let ch = bytes[i];
        i += 1;
        let next = bytes.get(i).copied();
        let kind = match ch {
            b' ' | b'\t' => continue,
            b'#' => {
                while i < bytes.len() && !matches!(bytes[i], b'\n' | b'\r') {
                    i += 1;
                }
                continue;
            }
            b'\n' | b'\r' => {
                if ch == b'\r' && next == Some(b'\n') {
                    i += 1;
                }
                Kind::Newline
            }
            b';' => Kind::Semi,
            b'(' => Kind::Left,
            b')' => Kind::Right,
            b',' => Kind::Comma,
            b'+' => Kind::Op(Operator::Add),
            b'-' if next != Some(b'>') => Kind::Op(Operator::Subtract),
            b'*' if next == Some(b'*') => {
                i += 1;
                Kind::Op(Operator::Power)
            }
            b'*' => Kind::Op(Operator::Multiply),
            b'/' => Kind::Op(Operator::Divide),
            b'^' => Kind::Op(Operator::Power),
            b'<' if next == Some(b'-') => {
                i += 1;
                Kind::Assign
            }
            b'=' if next != Some(b'=') => Kind::Equal,
            b if b.is_ascii_digit() || (b == b'.' && next.is_some_and(|x| x.is_ascii_digit())) => {
                let (number, end) = numeric(source, start)?;
                i = end;
                Kind::Numeric(number)
            }
            b'a'..=b'z' | b'A'..=b'Z' | b'.' => {
                while i < bytes.len()
                    && (bytes[i].is_ascii_alphanumeric() || matches!(bytes[i], b'_' | b'.'))
                {
                    i += 1;
                }
                let word = &source[start..i];
                match word {
                    "TRUE" => Kind::Numeric(Number::Logical(true)),
                    "FALSE" => Kind::Numeric(Number::Logical(false)),
                    "NULL" => Kind::Numeric(Number::Null),
                    "NA" => Kind::Numeric(Number::Missing(Type::Logical)),
                    "NA_real_" => Kind::Numeric(Number::Missing(Type::Double)),
                    "NA_integer_" => Kind::Numeric(Number::Missing(Type::Integer)),
                    "NaN" => Kind::Numeric(Number::Double(f64::NAN)),
                    "Inf" => Kind::Numeric(Number::Double(f64::INFINITY)),
                    "if" | "else" | "repeat" | "while" | "function" | "for" | "in" | "next"
                    | "break" | "NA_complex_" | "NA_character_" | "..." => {
                        Kind::Invalid("unsupported reserved name")
                    }
                    _ if word.starts_with("..")
                        && word.len() > 2
                        && digits(bytes, start + 2) == i =>
                    {
                        Kind::Invalid("unsupported reserved name")
                    }
                    _ => Kind::Word,
                }
            }
            _ => {
                while !source.is_char_boundary(i) {
                    i += 1;
                }
                Kind::Invalid("unsupported token")
            }
        };
        let span = Span { start, end: i };
        if tokens.len() == MAX_TOKENS {
            return Err(span.error("token limit exceeded"));
        }
        tokens.push(Token { kind, span });
    }
    tokens.push(Token {
        kind: Kind::End,
        span: Span { start: i, end: i },
    });
    Ok(tokens)
}
