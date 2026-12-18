       IDENTIFICATION DIVISION.
       PROGRAM-ID. SALARY-EX.
      * Original educational example (MIT License - CodeVouch).
      * Fictional payroll: 1.5x overtime above 40h, truncation without ROUNDED.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-LINE    PIC X(64) VALUE SPACES.
       01 WS-HOURS   PIC 9(3)V99 VALUE 0.
       01 WS-RATE    PIC 9(5)V99 VALUE 0.
       01 WS-OT      PIC 9(3)V99 VALUE 0.
       01 WS-GROSS   PIC 9(7)V99 VALUE 0.
       01 WS-TAX     PIC 9(7)V99 VALUE 0.
       01 WS-NET     PIC 9(7)V99 VALUE 0.
       PROCEDURE DIVISION.
           ACCEPT WS-LINE FROM SYSIN
           UNSTRING WS-LINE DELIMITED BY ALL SPACE
               INTO WS-HOURS WS-RATE
           END-UNSTRING
           IF WS-HOURS > 40
               COMPUTE WS-OT = WS-HOURS - 40
               COMPUTE WS-GROSS = (40 * WS-RATE) + (WS-OT * WS-RATE * 1.5)
           ELSE
               COMPUTE WS-GROSS = WS-HOURS * WS-RATE
           END-IF
           COMPUTE WS-TAX = WS-GROSS * 0.125
           COMPUTE WS-NET = WS-GROSS - WS-TAX
           DISPLAY WS-GROSS " " WS-TAX " " WS-NET
           STOP RUN.
