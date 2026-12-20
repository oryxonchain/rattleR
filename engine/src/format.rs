use crate::vector::missing;
use crate::{Cell, Type, Vector};

fn token(kind: Type, cell: Cell) -> String {
    match cell {
        None => "NA".to_owned(),
        Some(x) if kind == Type::Logical => if x == 0.0 { "FALSE" } else { "TRUE" }.to_owned(),
        Some(x) if x == f64::INFINITY => "Inf".to_owned(),
        Some(x) if x == f64::NEG_INFINITY => "-Inf".to_owned(),
        Some(x) if x.is_nan() => "NaN".to_owned(),
        Some(x) if x.abs() >= 1e16 || (x != 0.0 && x.abs() < 1e-5) => format!("{:e}", x),
        Some(x) => x.to_string(),
    }
}

impl Vector {
    /// Tab-separated fields for differential testing. Names in the accepted
    /// identifier grammar never contain commas, tabs or a literal dash.
    pub fn fields(&self) -> String {
        let values: Vec<String> = self.cells.iter().map(|&x| token(self.kind, x)).collect();
        let names = match &self.names {
            None => "-".to_owned(),
            Some(names) => names.join(","),
        };
        let mask: String = self
            .cells
            .iter()
            .map(|&x| if missing(x) { '1' } else { '0' })
            .collect();
        format!(
            "{}\t{}\t{}\t{}\t{}",
            self.kind.label(),
            self.cells.len(),
            values.join(","),
            names,
            mask
        )
    }

    /// Compact human-readable result. Use fields() for exact type information.
    pub fn text(&self) -> String {
        if self.cells.is_empty() {
            return match self.kind {
                Type::Null => "NULL".to_owned(),
                Type::Double => "numeric(0)".to_owned(),
                kind => format!("{}(0)", kind.label()),
            };
        }
        if self.cells.len() == 1 && self.names.is_none() {
            return token(self.kind, self.cells[0]);
        }
        let mut values = Vec::new();
        for (i, &cell) in self.cells.iter().enumerate() {
            let value = token(self.kind, cell);
            match &self.names {
                Some(names) if !names[i].is_empty() => {
                    values.push(format!("{} = {}", names[i], value))
                }
                _ => values.push(value),
            }
        }
        format!("c({})", values.join(", "))
    }
}
