import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Scanner;

public class Correct {
    public static void main(String[] args) {
        try (Scanner sc = new Scanner(System.in)) {
            if (!sc.hasNextLine()) return;
            String[] p = sc.nextLine().trim().split("\\s+");
            BigDecimal hours = new BigDecimal(p[0]);
            BigDecimal rate = new BigDecimal(p[1]);
            BigDecimal forty = BigDecimal.valueOf(40);
            BigDecimal gross = hours.compareTo(forty) > 0
                ? forty.multiply(rate).add(hours.subtract(forty).multiply(rate).multiply(new BigDecimal("1.5")))
                : hours.multiply(rate);
            gross = gross.setScale(2, RoundingMode.DOWN);
            BigDecimal tax = gross.multiply(new BigDecimal("0.125")).setScale(2, RoundingMode.DOWN);
            BigDecimal net = gross.subtract(tax).setScale(2, RoundingMode.DOWN);
            System.out.println(gross.toPlainString() + " " + tax.toPlainString() + " " + net.toPlainString());
        }
    }
}
