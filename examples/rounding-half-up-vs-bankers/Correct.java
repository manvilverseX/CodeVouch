import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Scanner;

/** Matches COBOL bare ROUNDED: half away from zero (RoundingMode.HALF_UP). */
public class Correct {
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
                .divide(BigDecimal.valueOf(360), 2, RoundingMode.HALF_UP);
            System.out.println(interest.toPlainString());
        }
    }
}
