# GNU R 4.6.2 reference map

This inventory describes a particular distribution. A binding can be a generic, a constant, a wrapper, or a repeated export. A grammar production is a syntactic form. None of these counts measure implementation progress.

| Index | Coverage | How to read it |
| --- | ---: | --- |
| [Grammar](grammar.tsv) | 93 productions | Source line in src/main/gram.y and the production without its action. The generated Bison parser also has one acceptance rule. |
| [Runtime tags](types.tsv) | 27 named values | Enum in src/include/Rinternals.h, including internal tags. |
| [Core registrations](primitives.tsv) | 773 rows | C handlers from src/main/names.c. Includes both platform alternatives. 768 rows apply to non-Windows builds. |
| [Namespaces](packages.tsv) | 29 packages | Base and recommended libraries, including packages without namespace exports. |
| [Exported bindings](exports.tsv) | 4,636 bindings | Linux x86-64. Formal parameter names for closures. A dash means no listed formals. |

## Rebuild

Use a clean installation with the same package versions. Run from the project root. The script reads registrations as data. No upstream C implementation is linked into the engine.

```sh
curl -fLO https://cran.r-project.org/src/base/R-4/R-4.6.2.tar.gz
tar -xzf R-4.6.2.tar.gz
python3 tools/map_core.py R-4.6.2
Rscript --vanilla tools/map_namespaces.R
```

The source archive used here has SHA-256 `c297040f6392b1dac6e5c0eb398422cfdaedf540ae2205edb9ad0d10cb10ee00`. Package exports can vary by platform and build. The parser checks the source count against the generated parser. The namespace script expects only the 29 reference packages with base or recommended priority. Tcl/Tk exports are listed even on a host without a display.

## Boundaries

Use [The R Language Definition](https://cran.r-project.org/doc/manuals/r-release/R-lang.html) for semantics, [R Internals](https://cran.r-project.org/doc/manuals/r-release/R-ints.html) for the runtime and [Writing R Extensions](https://cran.r-project.org/doc/manuals/r-release/R-exts.html) for the native API. The grammar and registration metadata derive from [GNU R source](https://cran.r-project.org/src/base/R-4/), copyright R Core Team and contributors, under [GNU GPL v2 or later](COPYING). Additional packages such as ggplot2 and dplyr are outside this inventory. Runtime-created symbols, method selection, unexported helpers and native libraries require separate behavioral tests.
