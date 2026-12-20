# GNU R 4.6.2 reference map

This inventory describes a particular distribution. A binding can be a generic, a constant, a wrapper, or a repeated export. A grammar production is a syntactic form. None of these counts measure implementation progress.

| Index | Coverage | How to read it |
| --- | ---: | --- |
| [Grammar](grammar.tsv) | 93 productions | Source line in src/main/gram.y and the production without its action. The generated Bison parser also has one acceptance rule. |
| [Runtime tags](types.tsv) | 27 named values | Enum in src/include/Rinternals.h, including internal tags. |
| [Core registrations](primitives.tsv) | 773 rows | C handlers from src/main/names.c. Includes both platform alternatives. 768 rows apply to non-Windows builds. |
| [Namespaces](packages.tsv) | 29 packages | Base and recommended libraries, including packages without namespace exports. |
| [Exported bindings](exports.tsv) | 4,636 bindings | Linux x86-64. Formal parameter names for closures. A dash means no listed formals. |

## Expression syntax

The [coverage table](scalars.tsv) pairs each grammar line with an example or a gap. Plain IDs point to the [scalar transcript](../reference/scalars.tsv). IDs beginning with `vector:` point to the [vector transcript](../reference/vectors.tsv). A case exercises only the scope listed in its row. For example, an empty call such as `c()` is accepted while `c(1,)` is rejected. The [CLI guide](../engine/README.md#supported-syntax) lists the supported calls.

## Rebuild

Run from the project root in a clean checkout with GNU R 4.6.2 and the [reference package versions](../reference/environment.tsv). The scripts overwrite the five generated inventory tables. Review the hand-maintained expression coverage separately when the grammar changes. Review the resulting diff.

```sh
set -e
mkdir -p build/map
curl -fL https://cran.r-project.org/src/base/R-4/R-4.6.2.tar.gz -o build/map/R-4.6.2.tar.gz
echo 'c297040f6392b1dac6e5c0eb398422cfdaedf540ae2205edb9ad0d10cb10ee00  build/map/R-4.6.2.tar.gz' | sha256sum -c -
tar -C build/map -xzf build/map/R-4.6.2.tar.gz
python3 tools/map_core.py build/map/R-4.6.2
Rscript --vanilla tools/map_namespaces.R
```

Package exports can vary by platform and build. The parser checks the source count against the generated parser. The namespace script expects only the 29 reference packages with base or recommended priority. Tcl/Tk exports are listed even on a host without a display.

## Boundaries

Use [The R Language Definition](https://cran.r-project.org/doc/manuals/r-release/R-lang.html) for semantics, [R Internals](https://cran.r-project.org/doc/manuals/r-release/R-ints.html) for the runtime and [Writing R Extensions](https://cran.r-project.org/doc/manuals/r-release/R-exts.html) for the native API. The grammar and registration metadata derive from [GNU R source](https://cran.r-project.org/src/base/R-4/), copyright R Core Team and contributors, under [GNU GPL v2 or later](COPYING). Additional packages such as ggplot2 and dplyr are outside this inventory. Runtime-created symbols, method selection, unexported helpers and native libraries require separate behavioral tests.
