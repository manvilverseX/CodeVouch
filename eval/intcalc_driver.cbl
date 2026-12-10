      ******************************************************************
      * CodeVouch eval driver: builds ACCTMAST.DAT from case accounts,
      * then CALLs the unmodified (or mutated copy of) INTCALC.
      * Stand-in until the sandbox INTCALC loader (R2) lands.
      ******************************************************************
       IDENTIFICATION DIVISION.
       PROGRAM-ID.    INTCALCDRV.

       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT CASE-FILE ASSIGN TO "intcalc_accounts.txt"
               ORGANIZATION IS LINE SEQUENTIAL.
           SELECT ACCOUNT-FILE ASSIGN TO "ACCTMAST.DAT"
               ORGANIZATION IS INDEXED
               ACCESS MODE IS DYNAMIC
               RECORD KEY IS ACCT-NUMBER
               FILE STATUS IS WS-STATUS.

       DATA DIVISION.
       FILE SECTION.
       FD  CASE-FILE.
       01  CASE-REC.
           05  IN-NUMBER                 PIC X(16).
           05  IN-TYPE                   PIC X(2).
           05  IN-STATUS                 PIC X(1).
           05  IN-BAL                    PIC X(20).
           05  IN-RATE                   PIC X(20).
           05  IN-OPEN                   PIC 9(8).
           05  IN-STMT                   PIC 9(8).

       FD  ACCOUNT-FILE.
       COPY ACCTREC.

       WORKING-STORAGE SECTION.
       01  WS-STATUS                     PIC X(2).
       01  WS-EOF                        PIC X(1) VALUE "N".

       PROCEDURE DIVISION.
       0000-MAIN.
           OPEN INPUT CASE-FILE
           OPEN OUTPUT ACCOUNT-FILE
           PERFORM UNTIL WS-EOF = "Y"
               READ CASE-FILE
                   AT END MOVE "Y" TO WS-EOF
                   NOT AT END PERFORM 1000-WRITE-ACCOUNT
               END-READ
           END-PERFORM
           CLOSE CASE-FILE
           CLOSE ACCOUNT-FILE
           CALL "INTCALC"
           STOP RUN.

       1000-WRITE-ACCOUNT.
           INITIALIZE ACCOUNT-MASTER-RECORD
           MOVE IN-NUMBER TO ACCT-NUMBER
           MOVE IN-TYPE   TO ACCT-TYPE
           MOVE IN-STATUS TO ACCT-STATUS
           COMPUTE ACCT-CURRENT-BAL = FUNCTION NUMVAL(IN-BAL)
           COMPUTE ACCT-INTEREST-RATE = FUNCTION NUMVAL(IN-RATE)
           MOVE IN-OPEN TO ACCT-OPEN-DATE
           MOVE IN-STMT TO ACCT-LAST-STMT-DATE
           WRITE ACCOUNT-MASTER-RECORD
               INVALID KEY
                   DISPLAY "DRIVER: duplicate account " IN-NUMBER
                   MOVE 1 TO RETURN-CODE
                   STOP RUN
           END-WRITE.
