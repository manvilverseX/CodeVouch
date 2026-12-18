       IDENTIFICATION DIVISION.
       PROGRAM-ID. INT-SIGN-EX.
      * Original educational example (MIT License - CodeVouch).
      * Unsigned PIC 9(5) drops the sign when statement date > run date.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-LINE        PIC X(64) VALUE SPACES.
       01 WS-BAL         PIC 9(9)V99 VALUE 0.
       01 WS-RATE        PIC 9(1)V9(6) VALUE 0.
       01 WS-DAYS        PIC S9(5) VALUE 0.
       01 WS-DISP-DAYS   PIC 9(5) VALUE 0.
       01 WS-INT         PIC 9(9)V99 VALUE 0.
       01 WS-DISP-INT    PIC Z(8)9.99 VALUE 0.
       PROCEDURE DIVISION.
           ACCEPT WS-LINE FROM SYSIN
           UNSTRING WS-LINE DELIMITED BY ALL SPACE
               INTO WS-BAL WS-RATE WS-DAYS
           END-UNSTRING
           MOVE WS-DAYS TO WS-DISP-DAYS
           COMPUTE WS-INT ROUNDED = (WS-BAL * WS-RATE * WS-DAYS) / 365
           MOVE WS-INT TO WS-DISP-INT
           DISPLAY WS-DISP-DAYS " " FUNCTION TRIM(WS-DISP-INT)
           STOP RUN.
