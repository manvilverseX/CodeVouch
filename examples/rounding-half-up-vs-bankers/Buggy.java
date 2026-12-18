import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Scanner;

/** Deliberately buggy translation using banker's rounding (HALF_EVEN) instead of HALF_UP. */
public class Buggy {
    public static void main(String[] args) {
        try (Scanner sc = new Scanner(System.in)) {
            if (!sc.hasNextLine()) return;
            String[] parts = sc.nextLine().trim().split("\\s+");
            BigDecimal principal = new BigDecimal(parts[0]);
            BigDecimal rate = new BigDecimal(parts[1]);
            BigDecimal days = new BigDecimal(parts[2]);
            BigDecimal interest = principal
                .multiply(rate)
                .multiply(days)
                .divide(BigDecimal.valueOf(360), 2, RoundingMode.HALF_EVEN);
            System.out.println(interest.toPlainString());
        }
    }
}
