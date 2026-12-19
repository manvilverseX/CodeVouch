import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Scanner;

/** Matches unsigned COBOL PIC 9(5) / PIC 9(9)V99 sign suppression. */
public class Correct {
    public static void main(String[] args) {
        try (Scanner sc = new Scanner(System.in)) {
            if (!sc.hasNextLine()) return;
            String[] p = sc.nextLine().trim().split("\\s+");
            BigDecimal bal = new BigDecimal(p[0]);
            BigDecimal rate = new BigDecimal(p[1]);
            int days = Integer.parseInt(p[2]);
            int absDays = Math.abs(days);
            BigDecimal interest = bal.multiply(rate)
                .multiply(BigDecimal.valueOf(days))
                .divide(BigDecimal.valueOf(365), 2, RoundingMode.HALF_UP)
                .abs();
            System.out.printf("%05d %s%n", absDays, interest.toPlainString());
        }
    }
}
