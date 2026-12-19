"""Index the public grammar and the C registration table in a clean GNU R source tree."""
import re
import sys
from pathlib import Path

root = Path(sys.argv[1])
assert (root / "VERSION").read_text().strip() == "4.6.2"
dest = Path("map")
dest.mkdir(exist_ok=True)

def save(name, names, rows):
    rows = list(rows)
    with (dest / (name + ".tsv")).open("w", encoding="utf-8", newline="") as out:
        print(names.replace(" ", "\t"), file=out)
        for row in rows:
            assert len(row) == len(names.split())
            print(*row, sep="\t", file=out)
    print(name, len(rows))

def lines(path):
    return enumerate((root / "src" / path).read_text(encoding="utf-8").splitlines(), start=1)

def registry():
    platform = "all"
    inside = False
    for lineno, line in lines("main/names.c"):
        if line.startswith("FUNTAB R_FunTab[]"):
            inside = True
        if not inside:
            continue
        if line.startswith("{NULL,"):
            return
        if line.startswith("#ifdef Win32"):
            platform = "windows"
        elif line.startswith("#else"):
            platform = "non-windows"
        elif line.startswith("#endif"):
            platform = "all"
        if not line.strip().startswith('{"'):
            continue
        rule = re.match(r'\s*\{"([^"]+)",\s*([^,]+),\s*([^,]+),\s*(\d+),\s*([^,]+),\s*\{([^,]+),\s*([^,]+),\s*(\d+)\}', line)
        if rule is None:
            raise ValueError((lineno,line))
        name, c, op, code, arity, pretty, prec, assoc = [s.strip() for s in rule.groups()]
        yield (name, platform, c, op, code, arity, "internal" if int(code)//10%10==1 else "primitive",
               "eager" if int(code)%10 else "special", pretty, prec, assoc, lineno)

def grammar():
    seen = False
    for lineno, line in lines("main/gram.y"):
        if line.strip() == "%%":
            if seen:
                return
            seen = True
            continue
        if not seen:
            continue
        match = re.match(r"^\s*(?:(\w+)\s*:|\|)\s*(.*)", line)
        if not match:
            continue
        if match.group(1):
            lhs = match.group(1)
        rhs = re.split(r"(?<!')\{", match.group(2))[0]
        yield (lineno,lhs," ".join(rhs.split()) or "(empty)")

def types():
    for lineno, line in lines("include/Rinternals.h"):
        m = re.match(r"\s*(\w+SXP)\s*=\s*(\d+)",line)
        if m:
            yield (lineno, *m.groups())

prims = list(registry())
rules = list(grammar())
n = re.search(r"#define YYNRULES\s+(\d+)", (root/"src/main/gram.c").read_text())
assert len(rules) + 1 == int(n.group(1)), len(rules)
assert len(prims) == 773, len(prims)
save("primitives","name platform handler opcode evaluation_code arity visibility arguments pretty_print precedence right_associative line",prims)
save("grammar","line symbol production",rules)
save("types","line name code",types())
print("Non-Windows registrations",sum(t[1]!="windows" for t in prims))
