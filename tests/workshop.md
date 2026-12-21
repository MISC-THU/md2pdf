# Workshop calibration log

**Bench** 3B
**Source** `calibration_fixture_2026_revision_two.archive`

## Readings

Check "alignment" at 25 °C. Repeat at 50% power & record ΔT, σ, and x₀.
The nominal tolerance is ±0.1 mm. Compare $a^2 + b^2 = c^2$.

- [x] Inspect the frame
- [ ] Replace the cable

1. Measure the reference.
2. Repeat the test.
   - Log a second measurement.
   - Keep the original sample.

| Slot | Observation | Result |
| ---: | :---------- | :----- |
| 11 | The arm returns to the starting position with the longer cable installed. | ✓ Pass |
| 12 | A repeated test shows a small drift after ten minutes. | ✗ Retest |

> Keep the test bench clear between measurements.

## Appendix

Use the [instructions](https://example.org/guide) or print this formula.

$$
\int_0^1 x^2\,dx = \frac{1}{3}
$$

```python
def compatible(a, b):
    return abs(a - b) < 0.1

symbols = r"_ % & { } ~ $ \ #"
```
