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

There are no payroll tax differences in any sample, and there are no
differences of any kind in 2022 and 2023.  Federal income tax
(`fiitax`) differs in only two samples: by $1.53 in 28 units in a21
(cause 2) and by at most $7.60 in 233 units in c26 (cause 4).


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
a21: 61 differences (|tc - pe| > 1) in 3 variables
variable  compared  count  max_abs  mean_abs
  fiitax     10000     28     1.53      1.53
    actc     10000      5   225.00    135.00
     v25     10000     28     1.53      1.53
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

There are no differences in 2022-2026.  Every 2021 difference is
explained by one of two causes:

| # | Years | Variable(s) | Units (a21) | Cause | Wrong model |
|---|---|---|---|---|---|
| 1 | 2021 | `actc` | 5 | Regular CTC phase-out reduces the ODC before the refundable CTC | TC |
| 2 | 2021 | `v25`, `fiitax` | 28 | EITC phase-out start for childless joint filers is $10 too low | TC |

### 1. 2021 refundable CTC and the ODC (TC error)

**Nature.**  Each `diff` is positive (TC's refundable CTC is larger)
and is at most $500, the credit for one other dependent (ODC).  Every
unit is a head of household with four or five dependents, at least one
of them 18 or older, and AGI well above $200,000.  The total credit
(`v22`) and `fiitax` agree in every one of these units, so the two
models differ only in how they split the same credit between its
refundable CTC and nonrefundable ODC parts.

**Cause.**  The 2021 Schedule 8812 gives the ODC first claim on the
whole credit left after both phase-outs: line 14a is the smaller of
line 7 (the ODC) and line 12 (the remaining credit), and only the
rest, line 14b, is refundable.  PE's `actc` equals line 14b in every
unit of the a21, b21, and c21 samples.

TC computes the credit in two pieces: `ChildDepTaxCredit` handles the
pre-ARPA CTC and the ODC, and `CTC_new` handles the ARPA increase
(`ctc_new`), all of which is refundable.  The regular phase-out above
$200,000/$400,000 is charged to the first piece before the second.
When that leaves less than the full ODC in the first piece while some
`ctc_new` remains, `odc = min(line7, line12)` uses a `line12` that
omits `ctc_new`, so TC's ODC is too small and its refundable CTC is
too large by the same amount.  Tax is unchanged in these samples only
because each unit's tax liability is large enough to absorb the ODC.
Joint units are unaffected in these samples because at the incomes
where this can happen the ARPA phase-out has already eliminated the
whole increase.

Before policyengine-taxsim was re-pinned on 2026-12-29, PE had a
larger error in the opposite direction (it counted part of the ODC as
refundable), which hid this TC error.  PE has since corrected its
error.

### 2. 2021 EITC phase-out start for childless joint filers (TC error)

**Nature.**  Every unit is a joint filer with no EITC qualifying child
and income in the EITC phase-out range.  Every `v25` diff is -$1.53,
which is 15.3% of $10, and `fiitax` is higher by the same amount.

**Cause.**  Rev. Proc. 2021-23 (section 4.01) gives 2021 threshold
phase-out amounts for a taxpayer with no qualifying children of
$11,610 and, for joint filers, $17,560, a difference of $5,950.  TC's
`EITC_ps_addon_MarriedJ` is $5,940 for `0kids` in 2021 (it is $5,950
for filers with children), so TC starts the phase-out at $17,550.
PE uses $17,560.


Letter b (2021-2026)
--------------------

Set `b` adds self-employment, business, S-corporation, investment,
rental, pension, Social Security, and unemployment income to the
set-`a` units.

```
===== b21 =====
b21: 8 differences (|tc - pe| > 1) in 1 variables
variable  compared  count  max_abs  mean_abs
    actc     10000      8    500.0    240.62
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

There are no `fiitax` differences, and there are no differences at all
in 2022-2026.  Every b21 difference is explained by set-`a` cause 1;
there are no new causes.

| # | Years | Variable(s) | Units (b21) | Cause | Wrong model |
|---|---|---|---|---|---|
| 1 | 2021 | `actc` | 8 | Regular CTC phase-out reduces the ODC before the refundable CTC | TC |


Letter c (2021-2026)
--------------------

Set `c` adds child-care expenses, property taxes, other itemized
deductions, and mortgage interest to the set-`b` units.

```
===== c21 =====
c21: 6 differences (|tc - pe| > 1) in 1 variables
variable  compared  count  max_abs  mean_abs
    actc     10000      6    500.0    395.83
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
c26: 3036 differences (|tc - pe| > 1) in 6 variables
variable  compared  count  max_abs  mean_abs
  fiitax     10000    233     7.60      7.53
     v17      7218    233    21.63     21.51
     v18     10000    234  1500.00     27.83
     v19       303      6     7.57      7.56
     v28     10000    233     7.60      7.53
     v26     10000   2097 17000.00   2043.65
```

Every difference is explained by one earlier cause and three new ones
(3-5).  All the `fiitax` differences are in c26 and come from cause 4:

| # | Years | Variable(s) | Units (c21/c22/c23/c24/c25/c26) | Cause | Wrong model |
|---|---|---|---|---|---|
| 1 | 2021 | `actc` | 6 / - / - / - / - / - | Regular CTC phase-out reduces the ODC before the refundable CTC | TC |
| 3 | all | `v18`, `v26` | 0 / 0 / 0 / 1 / 1 / 2 | Itemize-or-not tie broken differently when no tax is owed | neither |
| 4 | 2026 | `v17`, `v18`, `v19`, `v28`, `fiitax` | - / - / - / - / - / 233 | Section 68 reduction ignores the QBI deduction | TC |
| 5 | 2026 | `v26` | - / - / - / - / - / 2095 | Section 68 reduction not undone for the AMT | TC |

### 3. Itemizing when it does not change tax (convention)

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

### 4. Section 68 reduction and the QBI deduction (TC error)

**Nature.**  Every unit itemizes, has income above the start of the
37% bracket, and has a QBID of $400 (the new 2026 minimum deduction).
TC's itemized deductions (`v17`) are lower than PE's by $21.62, which
is 2/37 of $400, or by less when the income above the bracket start
is close to total itemized deductions.  Taxable income (`v18`) is
higher by the same amount, which raises `v28`, `fiitax`, and, where
it is compared, `v19` by at most $7.60.

**Cause.**  Beginning in 2026, IRC 68(a) (as amended by section 70111
of P.L. 119-21) reduces itemized deductions by 2/37 of the lesser of
(1) those deductions or (2) taxable income, determined without regard
to section 68 and increased by the itemized deductions, in excess of
the start of the 37% bracket.  That income measure is net of every
other deduction, including the QBID.  PE uses such a measure
(`taxable_income_before_itemized_deductions`).  TC's `ItemDed`, which
runs before the QBID is computed, uses AGI less personal exemptions,
and so overstates the reduction by 2/37 of the QBID whenever (2) is
the smaller amount.  The error is small in these samples because
their units with this much income get only the $400 minimum QBID (they
have no W-2 wages or property); it would be larger for units with a
larger QBID.

### 5. Section 68 reduction and the AMT (TC error)

**Nature.**  Every unit itemizes and has a section 68 reduction.  TC's
AMT income (`v26`) is higher than PE's by exactly the amount of TC's
reduction (at most $3,243) or, for MFS units subject to the
IRC 55(d)(2) addition to AMT income, by up to 1.5 times that amount
(at most $4,460).

**Cause.**  IRC 56(b)(1)(E) says that section 68 does not apply in
computing AMT income, so the reduction must be undone.  PE does that.
TC's `AMT` undoes the pre-2018 section 68 (Pease) limitation by
subtracting `c21040`, but the 2026 reduction is not included in
`c21040`, so it is never undone.  This changes no tax in these
samples because no c26 unit owes AMT in either model, but it would
overstate the tax of a unit that does owe AMT.


Errors found
------------

The comparison found four TC errors and no PE errors:

- **TC**: cause 1 (the 2021 split between the refundable CTC and the
  ODC departs from Schedule 8812 lines 14a-14b when the regular
  phase-out exceeds the pre-ARPA CTC), which leaves tax unchanged in
  these samples but would overstate the refund of a unit with less tax
  liability.
- **TC**: cause 2 (the 2021 `EITC_ps_addon_MarriedJ` value for filers
  with no children is $5,940 rather than $5,950).
- **TC**: cause 4 (the 2026 section 68 reduction ignores the QBID).
- **TC**: cause 5 (the 2026 section 68 reduction is not undone for the
  AMT).
- **Neither**: cause 3 (itemization tie-break when no tax is owed).
