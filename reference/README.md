# GNU R reference

The reference targets Debian 13 on x86-64 with Python 3.11 or later. For a minimal Debian installation, install the command line tools and shared libraries as root.

```sh
apt-get update
apt-get install -y --no-install-recommends ca-certificates curl dpkg make python3 \
  libblas3 liblapack3 libbz2-1.0 libdeflate0 libgomp1 libicu76 liblzma5 \
  libpcre2-8-0 libreadline8t64 libtirpc3t64 libzstd1 zlib1g
```

From the repository root, run as a regular user.

```sh
python3 tools/reference_env.py > /tmp/rattleR-environment.tsv
diff -u reference/environment.tsv /tmp/rattleR-environment.tsv
```

The first run fetches 16 binary packages from [CRAN for Debian](https://cran.r-project.org/bin/linux/debian/trixie-cran46/). The file [linux-amd64.sha256](linux-amd64.sha256) records filenames and SHA-256 digests from the CRAN package index. The runner checks each archive before extraction, including cached copies in `build/debs/`. Use `--offline` to require a full cache. A missing package or digest mismatch stops the run.

Each invocation extracts a fresh R installation under `build/`. Each R process runs with a separate temporary home, vanilla startup, a single library tree, the C locale, English messages, UTC and single-threaded numerical libraries. No system R installation or user configuration is needed.

[environment.tsv](environment.tsv) records the expected runtime and all 29 base and recommended package versions. The host still supplies its system libraries. For a reference upgrade, review the archive digests, manifest and [package map](../map/packages.tsv) together.

## Independent samples

In [replicates.csv](../examples/replicates.csv), each row is an independent sample and columns A and B are technical readings in percent. Only S3 lacks B. A missing B leaves one observed reading for that sample. Zero is a measurement.

| Sample | Calculation | Sample mean | Weight in the planned mean | Weight if pooled |
| --- | --- | ---: | ---: | ---: |
| S1 | (80 + 82) / 2 | 81% | 1/3 | 2/5 |
| S2 | (94 + 96) / 2 | 95% | 1/3 | 2/5 |
| S3 | 100 / 1 | 100% | 1/3 | 1/5 |

The planned mean is (81 + 95 + 100) / 3 = **92.0%** for three independent samples. Pooling gives (80 + 82 + 94 + 96 + 100) / 5 = **90.4%** for five readings. Pooling reduces the weight of S3 and moves the result down by **1.6 percentage points**.

[The study tests](../tests/replicates.R) check the raw readings, missingness, both denominators and both means against the hand calculations.
