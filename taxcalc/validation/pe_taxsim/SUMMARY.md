# Test Results Summary

The differences recorded in [`test_results.expect`](test_results.expect)
are explained below one assumption-set letter at a time.  Causes are
numbered consecutively across the letters, and a cause first explained
for one letter is not explained again for a later one.  A summary of
the causes that are errors in either model is at the end.

In the comparisons below, `diff = tc - pe`, Tax-Calculator (TC) runs
current-law policy plus [`pe_emulation.json`](pe_emulation.json), and
PolicyEngine (PE) is the pinned version of `policyengine-taxsim` in
[`pe_pin.json`](pe_pin.json) (run with `--scorp-treatment active`),
whose variables are described in [`VARIABLES.md`](VARIABLES.md).
The samples contain single, joint, head-of-household, and married
filing separately (MFS, `mstat=6`) units; MFS units never have
dependents.

There are no payroll tax or federal income tax (`fiitax`) differences
in any sample, and there are no differences of any kind in 2021, 2022,
and 2023.


Emulation conventions
---------------------

`pe_emulation.json` makes TC adopt three PE conventions, none of which
is an error in either model:

| # | TC parameter | Why |
|---|---|---|
| 1 | `eitc_claim_prob_scale = 9e99` | PE computes EITC entitlement (full take-up) |
| 2 | `actc_claim_prob_scale = 9e99` | PE computes ACTC entitlement (full take-up) |
| 3 | `SS_thd1 = SS_thd2 = 0` for MFS | PE treats every MFS filer as having lived with the spouse, so the taxable Social Security base amounts are zero |

Without (1) and (2), TC's random credit non-claiming zeroes the EITC
or ACTC of some units in each sample.  Without (3), TC treats every
MFS unit as having lived apart from the spouse all year (TC has no
lived-apart flag) and so applies the single filer's base amounts in
the taxable Social Security benefits worksheet.

The same lived-with-spouse assumption affects the credit for the
elderly (Schedule R).  PE allows no Schedule R credit to an MFS filer
who lived with the spouse (IRC 22(e)(1)), while TC's `SchR` treats
every MFS filer aged 65 or older as having lived apart all year
(Schedule R box 8) and uses the $3,750 initial amount.  This produces
no differences, so no emulation parameter is needed: TC's MFS credit
is positive only when AGI is below $12,500, which is less than the
MFS standard deduction, so the unit owes no tax for the credit to
offset.


Letter a (2021-2026)
--------------------

```
===== a21 =====
a21: 0 differences (|tc - pe| > 1) in 0 variables
===== a22 =====
a22: 0 differences (|tc - pe| > 1) in 0 variables
===== a23 =====
a23: 0 differences (|tc - pe| > 1) in 0 variables
===== a24 =====
a24: 0 differences (|tc - pe| > 1) in 0 variables
===== a25 =====
a25: 0 differences (|tc - pe| > 1) in 0 variables
===== a26 =====
a26: 0 differences (|tc - pe| > 1) in 0 variables
```

There are no differences in any year.


Letter b (2021-2026)
--------------------

Set `b` adds self-employment, business, S-corporation, investment,
rental, pension, Social Security, and unemployment income to the
set-`a` units.

```
===== b21 =====
b21: 0 differences (|tc - pe| > 1) in 0 variables
===== b22 =====
b22: 0 differences (|tc - pe| > 1) in 0 variables
===== b23 =====
b23: 0 differences (|tc - pe| > 1) in 0 variables
===== b24 =====
b24: 0 differences (|tc - pe| > 1) in 0 variables
===== b25 =====
b25: 0 differences (|tc - pe| > 1) in 0 variables
===== b26 =====
b26: 0 differences (|tc - pe| > 1) in 0 variables
```

There are no differences in any year.


Letter c (2021-2026)
--------------------

Set `c` adds child-care expenses, property taxes, other itemized
deductions, and mortgage interest to the set-`b` units.

```
===== c21 =====
c21: 0 differences (|tc - pe| > 1) in 0 variables
===== c22 =====
c22: 0 differences (|tc - pe| > 1) in 0 variables
===== c23 =====
c23: 0 differences (|tc - pe| > 1) in 0 variables
===== c24 =====
c24: 2 differences (|tc - pe| > 1) in 2 variables
variable  compared  count  max_abs  mean_abs
     v18     10000      1   1375.0    1375.0
     v26     10000      1  24000.0   24000.0
===== c25 =====
c25: 2 differences (|tc - pe| > 1) in 2 variables
variable  compared  count  max_abs  mean_abs
     v18     10000      1   1875.0    1875.0
     v26     10000      1  39000.0   39000.0
===== c26 =====
c26: 3 differences (|tc - pe| > 1) in 2 variables
variable  compared  count  max_abs  mean_abs
     v18     10000      1   1500.0    1500.0
     v26     10000      2  17000.0   15500.0
```

Every difference is explained by one cause, and there are no `fiitax`
differences:

| # | Years | Variable(s) | Units (c21/c22/c23/c24/c25/c26) | Cause | Wrong model |
|---|---|---|---|---|---|
| 1 | 2024-2026 | `v18`, `v26` | 0 / 0 / 0 / 1 / 1 / 2 | Itemize-or-not tie broken differently when no tax is owed | neither |

### 1. Itemizing when it does not change tax (convention)

**Nature.**

| Sample-id | `v18` PE | `v18` TC | `v26` PE | `v26` TC | `v26` diff |
|---|---|---|---|---|---|
| c24-6333 | 0 | 1,375 | -6,075 | 17,925 | 24,000 |
| c25-5391 | 0 | 1,875 | -5,500 | 33,500 | 39,000 |
| c26-1966 | 700 | 2,200 | 35,700 | 49,700 | 14,000 |
| c26-8631 | 0 | 0 | -250 | 16,750 | 17,000 |

These units have modest AGI, itemized deductions (mostly mortgage
interest and property tax) larger than the standard deduction, and
zero income tax before credits under either deduction: any taxable
income under the standard deduction is preferential income (qualified
dividends, `dwks10` > 0) taxed at 0%, so TC `taxbc` and PE `v28` are
zero.  `fiitax` agrees in all of them (where it is nonzero, it
consists entirely of refundable credits).

**Cause.**  PE itemizes and TC takes the standard deduction, because
the two models break a tie in tax liability differently:

- PE (`tax_unit_itemizes`): if the tax liabilities with and without
  itemizing are within $0.01, the unit itemizes when itemized
  deductions exceed the standard deduction, even when both
  liabilities are zero.
- TC (`Calculator._calc_one_year`): the same "itemize if `item >
  std`" tie-break applies only when `std_taxes > 0`; a unit owing no
  tax under either deduction takes the standard deduction.

The reported differences follow from that choice:

- `v26`: PE's AMT income is AGI minus the non-SALT itemized
  deductions (SALT is added back); TC's `c62100` for a
  standard-deduction filer is AGI.  In these units the `v26` diff
  equals PE's `v17` minus property tax.
- `v18`: PE subtracts the larger itemized total, so its taxable income
  is lower (or both are zero).
- `v13` and `v17` show no differences here because `compare.py`
  compares `v13` only for TC non-itemizers (and PE reports the same
  standard deduction) and `v17` only for TC itemizers.

The choice has no effect on any tax amount, so neither is an error
and these are reporting differences only.


Errors found
------------

The comparison finds no TC errors and no PE errors: cause 1 (the
itemization tie-break when no tax is owed) is an error in neither model.

The comparison found two TC errors for 2021, both of which have been
fixed and so cause no differences now: the credit for other dependents
(ODC) was not given first claim on the whole child tax credit, including
the ARPA increase, when the regular phase-out left less than the full
ODC in the pre-ARPA credit (2021 Schedule 8812 lines 14a-14b); and
`EITC_ps_addon_MarriedJ` for filers with no children was $5,940 rather
than $5,950 (Rev. Proc. 2021-23, section 4.01).

The comparison also found two TC errors in the reduction of itemized
deductions under IRC 68 that begins in 2026, both of which have been
fixed and so cause no differences now: the reduction ignored the QBID
in measuring income (IRC 68(a)(2)), and it was not undone in computing
AMT income (IRC 56(b)(1)).
