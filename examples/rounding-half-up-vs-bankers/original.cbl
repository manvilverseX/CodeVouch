       IDENTIFICATION DIVISION.
       PROGRAM-ID. ROUNDING-EX.
      * Original educational example (MIT License - CodeVouch).
      * Reads "PRINCIPAL RATE DAYS" on stdin and prints rounded interest (HALF_UP).
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-LINE          PIC X(64) VALUE SPACES.
       01 WS-PRINCIPAL     PIC 9(9)V99 VALUE 0.
       01 WS-RATE          PIC 9(1)V9(6) VALUE 0.
       01 WS-DAYS          PIC 9(5) VALUE 0.
       01 WS-INTEREST      PIC 9(9)V99 VALUE 0.
       01 WS-OUT           PIC Z(8)9.99 VALUE 0.
       PROCEDURE DIVISION.
           ACCEPT WS-LINE FROM SYSIN
           UNSTRING WS-LINE DELIMITED BY ALL SPACE
               INTO WS-PRINCIPAL WS-RATE WS-DAYS
           END-UNSTRING
           COMPUTE WS-INTEREST ROUNDED =
               (WS-PRINCIPAL * WS-RATE * WS-DAYS) / 360
           MOVE WS-INTEREST TO WS-OUT
           DISPLAY FUNCTION TRIM(WS-OUT)
           STOP RUN.
