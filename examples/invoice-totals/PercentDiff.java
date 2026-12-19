import java.math.BigDecimal;
import java.math.RoundingMode;

/** Emits a trailing '%' after the tax rate; flagged by strict-v2, ignored by legacy-v1. */
public class PercentDiff {
    public static void main(String[] args) {
        BigDecimal subtotal = new BigDecimal("100.00");
        BigDecimal rate = new BigDecimal("8.25");
        BigDecimal tax = subtotal.multiply(rate).divide(new BigDecimal("100"), 2, RoundingMode.HALF_UP);
        System.out.println(subtotal + " " + rate + "% " + tax + " " + subtotal.add(tax));
    }
}
