//! Finite intermediate values for GNU R's x86-64 sum and mean.
//!
//! The pinned runtime accumulates in long double. Rounding every intermediate
//! to f64 instead loses small residuals and can overflow before division.
//! A signed 64-bit significand (stored in i128) and an independent exponent
//! keep the same precision on both native and WebAssembly builds.

#[derive(Clone, Copy)]
pub(crate) struct Extended {
    // Value = units * 2^scale. A nonzero magnitude has exactly 64 bits.
    units: i128,
    scale: i32,
}

fn round_even(magnitude: i128, shift: u32) -> i128 {
    if shift == 0 {
        return magnitude;
    }
    let whole = magnitude >> shift;
    let remainder = magnitude - (whole << shift);
    let half = 1_i128 << (shift - 1);
    if remainder > half || (remainder == half && whole & 1 != 0) {
        whole + 1
    } else {
        whole
    }
}

impl Extended {
    pub const ZERO: Self = Self { units: 0, scale: 0 };

    fn normalize(units: i128, mut scale: i32) -> Self {
        if units == 0 {
            return Self::ZERO;
        }
        let mut mag = units.abs();
        let shift = 64 - mag.leading_zeros() as i32;
        if shift > 0 {
            mag = round_even(mag, shift as u32);
        } else {
            mag <<= -shift;
        }
        scale += shift;
        if mag == 1_i128 << 64 {
            mag >>= 1;
            scale += 1;
        }
        Self {
            units: if units < 0 { -mag } else { mag },
            scale,
        }
    }

    pub fn finite(x: f64) -> Self {
        let bits = x.to_bits();
        let exponent = ((bits >> 52) & 2047) as i32;
        let mut sig = (bits & ((1_u64 << 52) - 1)) as i128;
        if exponent != 0 {
            sig += 1_i128 << 52;
        }
        Self::normalize(if x < 0.0 { -sig } else { sig }, exponent.max(1) - 1075)
    }

    pub fn negative(self) -> Self {
        Self {
            units: -self.units,
            scale: self.scale,
        }
    }

    pub fn add(self, other: Self) -> Self {
        if self.units == 0 {
            return other;
        }
        if other.units == 0 {
            return self;
        }
        let (a, b) = if self.scale >= other.scale {
            (self, other)
        } else {
            (other, self)
        };
        // Two guard bits and one sticky bit suffice even when the leading
        // bit is lost in subtraction. Near cancellation is aligned exactly.
        let gap = (a.scale - b.scale).min(68);
        let small = b.units.abs() << 3;
        let mut aligned = small >> gap;
        if (aligned << gap) != small {
            aligned |= 1;
        }
        let tail = if b.units < 0 { -aligned } else { aligned };
        Self::normalize((a.units << 3) + tail, a.scale - 3)
    }

    /// The caller supplies a nonzero count bounded by the element budget.
    pub fn divide(self, count: usize) -> Self {
        let n = count as i128;
        let numerator = self.units.abs() << 32;
        let mut q = numerator / n;
        if numerator % n != 0 {
            q |= 1;
        }
        Self::normalize(if self.units < 0 { -q } else { q }, self.scale - 32)
    }

    pub fn as_double(self) -> f64 {
        if self.units == 0 {
            return 0.0;
        }
        let sign = if self.units < 0 { 1_u64 << 63 } else { 0 };
        let exp = self.scale + 63 + 1023;
        let bits = if exp > 2046 {
            2047_u64 << 52
        } else if exp < -52 {
            0
        } else if exp <= 0 {
            round_even(self.units.abs(), (12 - exp) as u32) as u64
        } else {
            // The rounded leading bit supplies the last unit of exponent.
            (((exp - 1) as u64) << 52) + round_even(self.units.abs(), 11) as u64
        };
        f64::from_bits(sign | bits)
    }
}
