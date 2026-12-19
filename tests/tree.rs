use rattler::{parse, Expr, Function, Operator, MAX_DEPTH};

#[test]
fn power_stays_inside_the_prefix_sign() {
    let tree = parse("-2^2").unwrap();
    let nodes = tree.nodes();
    let top = &nodes[tree.statements()[0]];
    let Expr::Unary {
        negative: true,
        value,
        op,
    } = &top.expr
    else {
        panic!()
    };
    assert_eq!((op.start, op.end), (0, 1));
    assert!(matches!(
        nodes[*value].expr,
        Expr::Binary {
            operator: Operator::Power,
            ..
        }
    ));
}

#[test]
fn nodes_retain_the_original_source_ranges() {
    let source = "# µg\r\nz <- log(base = 2, x = (8))";
    let tree = parse(source).unwrap();
    let nodes = tree.nodes();
    let assignment = &nodes[tree.statements()[0]];
    let Expr::Assign { name, op, value } = &assignment.expr else {
        panic!()
    };
    assert_eq!(name.span.location(source), (2, 1));
    assert_eq!(&source[op.start..op.end], "<-");
    let Expr::Call {
        function: Function::Log,
        arguments,
        callee,
    } = &nodes[*value].expr
    else {
        panic!()
    };
    assert_eq!(callee.location(source), (2, 6));
    let x = &arguments[1];
    assert_eq!(x.name.as_ref().unwrap().text, "x");
    assert_eq!(&source[x.span.start..x.span.end], "x = (8)");
    let inner = nodes[x.value].span;
    assert_eq!(&source[inner.start..inner.end], "(8)");
    assert_eq!(assignment.span.end, source.len());
}

#[test]
fn signs_have_a_hard_depth_limit() {
    let last = "-".repeat(MAX_DEPTH - 1) + "2";
    assert!(parse(&last).is_ok());
    assert!(parse(&format!("-{last}")).is_err());
}

#[test]
fn a_complete_line_and_an_unfinished_operator_differ() {
    assert_eq!(parse("2\n+3").unwrap().statements().len(), 2);
    assert_eq!(parse("2 +\n3").unwrap().statements().len(), 1);
    assert_eq!(parse("(2\n+3)").unwrap().statements().len(), 1);
}

#[test]
fn no_prefix_tree_on_bad_input() {
    for source in ["1; 2 +", "x <- 1\n f(1)", "2; 3 = 1", "1; 2 **", "3(1)"] {
        assert!(parse(source).is_err(), "{source:?}");
    }
}
