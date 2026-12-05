# Data Profile

Summary of the raw files. Details: `notebooks/01_profiling.ipynb`.

## 1. Files

| File | Rows | Columns | Format |
|---|---|---|---|
| `Loan_status_2007-2020Q3.gzip` (accepted) | 2,925,493 | 142 | Plain CSV, despite the `.gzip` name |
| `rejected_2007_to_2018Q4.csv.gz` (rejected) | 27,648,741 | 9 | Real gzip |

- Accepted grain: one row = one loan. `id` is unique.

## 2. Dates covered

- Accepted: June 2007 to September 2020.
- Rejected: 2007 to 2018 (from the file name; dates not yet checked).

## 3. Data problems

- One accepted row is a title line, not a loan, leaving 2,925,492 loans.
- `Unnamed: 0` is a row number that restarts. It has no meaning.
- Some numbers and dates are stored as text (`term`, `int_rate`, `revol_util`, `emp_length`, `issue_d`).
- Loan status has 10 values, including "Issued" and two old-credit-policy statuses.
- Rejected column names have capitals and spaces.

## 4. Empty values

- 35 accepted columns are more than 50% empty.
- Joint-borrower columns are mostly empty because most loans have one borrower.
- Some columns started later (`tot_coll_amt` from 2012, `open_acc_6m` from 2015).
- Rejected `Risk_Score` is 66.9% empty.

## 5. Decisions

- Loan amount = `funded_amnt`. It differs from `loan_amnt` in 2,065 loans and from `funded_amnt_inv` in 161,265.
- Staging will remove the title row and `Unnamed: 0`, fix types and rename columns.
- Loan status is matched on the exact text (see `docs/metric_definitions.md`).

## 6. Limitations

- US data only.
- Accepted and rejected files end at different dates.
- We only see results for approved loans (selection bias).
