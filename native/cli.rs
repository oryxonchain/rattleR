use rattler::{parse, Error, Span, MAX_BYTES};
use std::io::{self, Read};

fn fail(source: &str, error: Error) -> ! {
    let (line, column) = error.span.location(source);
    eprintln!("line {}, column {}: {}", line, column, error.message);
    std::process::exit(1)
}

fn main() {
    let mut args = std::env::args_os().skip(1);
    let mode = match args.next() {
        None => "text",
        Some(arg) if arg == "--typed" && args.next().is_none() => "typed",
        Some(arg) if arg == "--fields" && args.next().is_none() => "fields",
        _ => {
            eprintln!("usage: rattleR [--typed | --fields] < input.R");
            std::process::exit(2);
        }
    };
    let mut bytes = Vec::new();
    if io::stdin()
        .take((MAX_BYTES + 1) as u64)
        .read_to_end(&mut bytes)
        .is_err()
    {
        eprintln!("could not read standard input");
        std::process::exit(2);
    }
    let source = match std::str::from_utf8(&bytes) {
        Ok(text) => text,
        Err(e) => {
            let start = e.valid_up_to();
            let prefix = std::str::from_utf8(&bytes[..start]).unwrap();
            let message = if bytes.len() > MAX_BYTES {
                "input exceeds byte limit"
            } else {
                "invalid UTF-8"
            };
            fail(
                prefix,
                Error {
                    span: Span { start, end: start },
                    message: message.to_owned(),
                },
            );
        }
    };
    match parse(source).and_then(|program| program.evaluate()) {
        Ok(result) => {
            for warning in result.warnings {
                eprintln!("warning: {}", warning);
            }
            let value = result.value;
            match mode {
                "fields" => println!("{}", value.fields()),
                "typed" => println!("{}\t{}", value.kind().label(), value.text()),
                _ => println!("{}", value.text()),
            }
        }
        Err(error) => fail(source, error),
    }
}
