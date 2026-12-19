import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Scanner;

/** Deliberately buggy translation that keeps the minus sign when statement date > as_of_date. */
public class Buggy {
    public static void main(String[] args) {
        try (Scanner sc = new Scanner(System.in)) {
            if (!sc.hasNextLine()) return;
            String[] p = sc.nextLine().trim().split("\\s+");
            BigDecimal bal = new BigDecimal(p[0]);
            BigDecimal rate = new BigDecimal(p[1]);
            int days = Integer.parseInt(p[2]);
            BigDecimal interest = bal.multiply(rate)
                .multiply(BigDecimal.valueOf(days))
                .divide(BigDecimal.valueOf(365), 2, RoundingMode.HALF_UP);
            System.out.printf("%d %s%n", days, interest.toPlainString());
        }
    }
}
