       IDENTIFICATION DIVISION.
       PROGRAM-ID. FIXEDREC-EX.
      * Original educational example (MIT License - CodeVouch).
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-REC.
          05 WS-ACCT-ID   PIC X(10) VALUE "ACCT1     ".
          05 WS-BRANCH    PIC 9(4)  VALUE 0042.
          05 WS-CODE      PIC X(6)  VALUE "ACTIVE".
       PROCEDURE DIVISION.
           DISPLAY WS-REC
           STOP RUN.
