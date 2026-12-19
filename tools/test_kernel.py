"""Exercise the executable expressions separately from their AnTT contracts."""
from pathlib import Path
import subprocess
import tempfile

source = Path('kernel/src/lib.rt').read_text(encoding='utf-8')
def contracts(line):
    return line.strip().startswith(('#[total]', 'requires {', 'ensures {'))
code = '\n'.join(line for line in source.splitlines() if not contracts(line))
with tempfile.TemporaryDirectory() as tmp:
    main = Path(tmp) / 'kernel.rs'
    main.write_text(code + """
fn main() {
    assert_eq!(numerator(800, 820, 940, 960, 1000, 1501), 5520);
    assert_eq!(label_tenths(5520), 920);
    assert_eq!(bar_width(5520), 184);
    for a in 0..=1500 {
        for b in 0..=1501 {
            let raw = if b == 1501 { a as f64 } else { (a + b) as f64 / 2.0 };
            assert_eq!(slots(a, b) as f64, 2.0 * raw);
        }
    }
    for s in 0..=9000 {
        assert_eq!(label_tenths(s), (s as f64 / 6.0).round_ties_even() as u32);
        assert_eq!(bar_width(s), (s as f64 / 30.0).round_ties_even() as u32);
    }
}
""", encoding='utf-8')
    exe = Path(tmp) / 'kernel'
    subprocess.run(['rustc', '--edition=2021', main, '-o', exe], check=True)
    subprocess.run([exe], check=True)
print('Rust projection passed all 2,254,502 reading pairs and 9,001 possible numerators.')
