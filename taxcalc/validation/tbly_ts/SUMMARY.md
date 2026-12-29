# Test Results Summary

The differences recorded in [`test_results.expect`](test_results.expect)
are explained below.  The differences found when this workflow
compared Tax-Calculator with the R Tax-Simulator, which
tax-simulator-gpu replaces, are listed at the end.

In the comparisons below, `diff = tc - ts`, Tax-Calculator (TC) runs
current-law policy plus [`ts_emulation.json`](ts_emulation.json), and
tax-simulator-gpu (TS) is the pinned version in
[`ts_pin.json`](ts_pin.json) run with its default tax law, unchanged
(see [`VARIABLES.md`](VARIABLES.md)).  So a TS tax law parameter value
that differs from the IRS or SSA published value that TC uses shows up
as a difference.  The samples contain single, joint,
head-of-household, and married filing separately (MFS, `mstat=6`)
units; MFS units never have dependents.


Emulation conventions
---------------------

`ts_emulation.json` makes TC adopt three TS conventions, none of which
is an error in either model:

| # | TC parameter | Why |
|---|---|---|
| 1 | `eitc_claim_prob_scale = 9e99` | TS computes EITC entitlement (full take-up) |
| 2 | `actc_claim_prob_scale = 9e99` | TS computes ACTC entitlement (full take-up) |
| 3 | `CR_SchR_hc = 1` | TS does not compute the Schedule R credit for the elderly: it is the exogenous input `old_cred`, which `run_ts.py` zero-fills |

Without (1) and (2), TC's random credit non-claiming zeroes the EITC
or ACTC of a few hundred units in each set-`a` sample.  Without (3),
about twenty 2023-2024 set-`a` single filers aged 65 or older with
$16,000-$17,000 of wages have TC tax $30-$38 lower than TS tax.


Results
-------

```
===== a23 =====
a23: 0 differences (|tc - ts| > 1) in 0 variables
===== a24 =====
a24: 12098 differences (|tc - ts| > 1) in 2 variables
variable  compared  count  max_abs  mean_abs
    fica     10000   6049    297.6    180.48
   tfica     10000   6049    148.8     90.24
===== a25 =====
a25: 11848 differences (|tc - ts| > 1) in 2 variables
variable  compared  count  max_abs  mean_abs
    fica     10000   5924    148.8     89.66
   tfica     10000   5924     74.4     44.83
===== a26 =====
a26: 11628 differences (|tc - ts| > 1) in 2 variables
variable  compared  count  max_abs  mean_abs
    fica     10000   5814    520.8    313.17
   tfica     10000   5814    260.4    156.58
===== b23 =====
b23: 17322 differences (|tc - ts| > 1) in 4 variables
variable  compared  count  max_abs  mean_abs
  fiitax     10000   8504   969.00    419.65
     v28     10000     18     1.25      1.25
    niit     10000   8413   969.00    423.01
     v22     10000    387    49.92     25.58
===== b24 =====
b24: 39743 differences (|tc - ts| > 1) in 11 variables
variable  compared  count  max_abs  mean_abs
  fiitax     10000   8435   912.00    412.57
    fica     10000   7366   297.61    187.85
   tfica     10000   7366   297.61    113.55
     v10     10000   1861   148.80     77.69
    qbid     10000    318   110.50     23.06
     v18     10000   1861   259.30     79.11
     v19       304     59    52.08     26.34
     v28     10000   1877    82.98     26.80
     v26     10000   1861   259.30     79.17
    niit     10000   8334   912.00    422.30
     v22     10000    405    48.66     26.30
===== b25 =====
b25: 39940 differences (|tc - ts| > 1) in 11 variables
variable  compared  count  max_abs  mean_abs
  fiitax     10000   8466   923.40    414.24
    fica     10000   7234   148.81     93.05
   tfica     10000   7234   148.81     56.96
     v10     10000   1950    74.40     38.72
    qbid     10000    320    57.95     11.82
     v18     10000   1950   132.36     39.41
     v19       332     64    27.53     14.05
     v28     10000   1965    42.35     13.39
     v26     10000   1950   132.36     39.42
    niit     10000   8385   923.40    420.14
     v22     10000    422    48.74     24.45
===== b26 =====
b26: 40014 differences (|tc - ts| > 1) in 11 variables
variable  compared  count  max_abs  mean_abs
  fiitax     10000   8525   946.20    410.78
    fica     10000   7262   520.81    325.71
   tfica     10000   7262   520.80    198.64
     v10     10000   1918   260.40    135.49
    qbid     10000    383   400.00     37.71
     v18     10000   1921   401.42    138.98
     v19       285     41    96.35     46.85
     v28     10000   1921   140.50     47.61
     v26     10000   1921   401.42    139.28
    niit     10000   8432   946.20    424.91
     v22     10000    428    49.80     23.91
===== c23 =====
c23: 17192 differences (|tc - ts| > 1) in 4 variables
variable  compared  count  max_abs  mean_abs
  fiitax     10000   8429   957.60    419.88
     v28     10000     21     1.25      1.25
    niit     10000   8342   957.60    423.01
     v22     10000    400    49.92     25.94
===== c24 =====
c24: 40445 differences (|tc - ts| > 1) in 13 variables
variable  compared  count  max_abs  mean_abs
  fiitax     10000   8488   991.80    412.75
    fica     10000   7432   297.61    188.06
   tfica     10000   7432   297.61    114.68
     v10     10000   1973   148.80     77.80
     v13      2682      1 16550.00  16550.00
    qbid     10000    350   115.08     25.87
     v18     10000   1974  1375.00     80.66
     v19       338     71    84.44     27.86
     v28     10000   1985    84.44     27.11
     v26     10000   1974 24000.00     92.13
    niit     10000   8403   991.80    422.27
     v22     10000    360    49.93     24.08
     v24     10000      2     8.00      6.44
===== c25 =====
c25: 40165 differences (|tc - ts| > 1) in 13 variables
variable  compared  count  max_abs  mean_abs
  fiitax     10000   8466   980.40    413.96
    fica     10000   7309   148.81     93.20
   tfica     10000   7309   148.80     56.81
     v10     10000   1933    74.40     38.60
     v13      2479      1 25625.00  25625.00
     v17      7521     79    22.32      9.54
    qbid     10000    366    50.14     12.81
     v18     10000   1934  1875.00     40.82
     v19       302     55    39.84     14.07
     v28     10000   1951    39.84     13.42
     v26     10000   1934 39000.00     59.63
    niit     10000   8386   980.40    419.68
     v22     10000    442    49.86     25.52
===== c26 =====
c26: 48146 differences (|tc - ts| > 1) in 15 variables
variable  compared  count  max_abs  mean_abs
  fiitax     10000   8536  1069.20    438.46
    fica     10000   7205   520.81    325.89
   tfica     10000   7205   520.80    201.10
     v10     10000   2036   260.40    135.04
     v13      2783     73 35500.00  24245.89
     v17      7217   2220  2702.70    448.65
    qbid     10000    489   400.00     41.94
     v18     10000   3794  5500.00    315.92
     v19       303    117   717.03    118.59
     v28     10000   3792   991.52    112.86
     v26     10000   3759 33000.00   1539.92
    niit     10000   8359   957.60    424.90
     v22     10000    449    49.97     24.37
    actc     10000      6    39.00     15.17
     v24     10000    106    59.25     17.24
```

Every difference is explained by one of the eleven causes below.  For
2023-2025, this was checked by rerunning TC with a scratch copy of
`ts_emulation.json` that also sets the TC parameters of causes 2 and 3
to the TS values: then the only differences left are those of causes
1, 4, 5, and 6, and in every unit the `fiitax` difference equals the
`niit` difference less the `v22` and `v24` differences (to within
$0.50, the size of a few EITC rounding differences that are within
the $1 tolerance).  For 2026, it was checked by rerunning a scratch
copy of TC changed to follow the TS rule for every cause: then there
are no differences in a26, b26, and c26.  The number of 2026 units
given below for each of causes 7-11 is the number that differ when the
scratch copy follows the TS rule for every cause but that one.  So the
numbers for causes 7, 9, and 10 are based on the TS threshold of cause
8 and include some MFS units (110, 24, and 103 units, respectively)
with income between that threshold and the start of the 37% bracket.

| # | Years | Variable(s) | Cause | Wrong model |
|---|---|---|---|---|
| 1 | all | `niit`, `fiitax` | Net investment income scaled by 0.7 | TS (calibration) |
| 2 | 2024-2026 | `fica`, `tfica`, and through the SECA deduction `v10`, `v17`, `qbid`, `v18`, `v19`, `v28`, `v26`, `fiitax` | OASDI maximum taxable earnings | TS (parameter) |
| 3 | 2023-2025 | `v28`, `fiitax` | MFS 20% capital gains bracket | TS (parameter) |
| 4 | all | `v22`, `fiitax` | Smoothed child tax credit phase-out | TS (law specification) |
| 5 | all | `v24`, `v22`, `actc`, `fiitax` | Smoothed child care credit rate phase-down | TS (law specification) |
| 6 | all | `v13`, `v18`, `v26` | Itemize-or-not tie broken differently | neither |
| 7 | 2026 | `v17`, `v13`, `qbid`, `v18`, `v19`, `v28`, `v26`, `fiitax` | Section 68 reduction does not apply to SALT | TS (law specification) |
| 8 | 2026 | `v17`, `v18`, `v19`, `v28`, `fiitax` | MFS income threshold of the section 68 reduction | TS (parameter) |
| 9 | 2026 | `v17`, `v18`, `v19`, `v28`, `fiitax` | Section 68 reduction ignores the QBI deduction | TC |
| 10 | 2026 | `v26` | Section 68 reduction not undone for the AMT | TC |
| 11 | 2026 | `qbid`, `v18`, `v28`, `v26`, `v22`, `actc`, `fiitax` | Minimum QBI deduction eligibility and limit | TS (logic) |

### 1. NIIT net investment income scaled by 0.7 (TS calibration)

**Nature.**  In about 84% of the set-`b` and set-`c` units (8,334 to
8,432 units per sample) TS's net investment income tax is 70% of TC's.
For example, b23-4 (MFS, AGI $279,800, net investment income of
$46,000: $16,000 of interest, $1,000 of dividends, $3,000 of net
capital gain, and $26,000 of rent): TC `niit` 3.8% x 46,000 = $1,748,
TS $1,223.60.  In the other differing units TC's NIIT is limited by
the excess of AGI over the threshold, and TS's is not, or less so, so
TS's NIIT is between 70% and 100% of TC's.

**Cause.**  TS's `niit.py` multiplies net investment income by 0.7
("Assumed: 70% of the computed base, to allow for Form 8960 components
the PUF does not report"), a calibration for gaps in the PUF-based tax
base rather than a statement of law (IRC 1411 has no such factor).  It
is a TS modeling choice that cannot be emulated exactly in TC (scaling
`NIIT_rt` would also scale the tax of units limited by AGI), so it is
documented here.

### 2. OASDI maximum taxable earnings in 2024-2026 (TS parameter)

**Nature.**  TS's OASDI maximum taxable earnings are $167,400 in 2024,
$175,500 in 2025, and $182,400 in 2026, while the SSA-announced values
used by TC are $168,600, $176,100, and $184,500.  So every earner with
wages or self-employment earnings above the TS maximum pays more OASDI
tax in TC: up to 12.4% (employee plus employer) of $1,200 = $148.80 per
earner in 2024, of $600 = $74.40 in 2025, and of $2,100 = $260.40 in
2026, which is $297.60, $148.80, and $520.80 for a couple with two such
earners.  This accounts for every `fica` and `tfica` difference (5,814
to 7,432 units in the 2024-2026 samples).  For self-employed units the
larger TC SECA tax means a larger deduction for one-half of SECA tax,
so TC's AGI (`v10`) is lower by up to $74.40 (2024), $37.20 (2025), or
$130.20 (2026) per earner, which changes taxable income (`v18`), the
QBI deduction (`qbid`), the 2025-2026 SALT limitation and so itemized
deductions (`v17`), AMT income (`v26`), the regular tax (`v19`, `v28`),
and `fiitax` in about 1,900 to 2,000 units of each 2024-2026 set-`b`
and set-`c` sample.  The larger `v18` and `v26` differences in c24 and
c25 are those of cause 6, and those in c26 are those of causes 6-8 and
10.

**Cause.**  TS's `pr.yaml` gives the OASDI maximum only through 2023
(when its value, $160,200, is the SSA value) and indexes later values
with its average wage index series (from the pinned Macro-Projections
publication), rather than using the values SSA announced.

### 3. MFS 20% capital gains bracket (TS parameter)

**Nature.**  TS's MFS taxable income threshold of the 20% capital
gains rate is $276,925 in 2023, $291,875 in 2024, and $300,025 in
2025, $25 more than the IRS-published values used by TC ($276,900,
$291,850, and $300,000).  So the regular tax (`v28`) and `fiitax` of
MFS units with preferential income taxed above the IRS threshold are
5% x $25 = $1.25 more in TC (12 to 21 units per set-`b` and set-`c`
sample).

**Cause.**  TS's `pref.yaml` sets the MFS threshold to exactly
one-half of the joint threshold ($553,850 / 2 = $276,925 in 2023),
but the IRS-published MFS thresholds are one-half of the joint
threshold rounded down to a multiple of $50.  In 2026 one-half of the
joint threshold ($613,700 / 2 = $306,850) is a multiple of $50, so the
two models use the same threshold and there is no difference.

### 4. Child tax credit phase-out not rounded (TS law specification)

**Nature.**  In 360 to 449 units per set-`b` and set-`c` sample, TS's
nonrefundable child tax credit (`v22`) is up to $50 larger than TC's.
For example, b23-13: TC `v22` $1,150, TS $1,197.50.

**Cause.**  IRC 24(b)(1) reduces the credit by $50 for each $1,000,
or fraction thereof, by which modified AGI exceeds the threshold.  TC
rounds the excess up to a multiple of $1,000; TS's default law
(`ctc.yaml`, `po_discrete: 0`) reduces the credit by 5% of the excess
itself.  tax-simulator-gpu's `ARCHITECTURE.md` says that such a
smoothed version of a statutory step is a deliberate change in policy
specification, made so that marginal tax rates, which TS computes as
derivatives, are well defined.  So TS's phase-out is $0-$50 smaller.

### 5. Child care credit rate not rounded (TS law specification)

**Nature.**  In two c24 units the child and dependent care credit
(`v24`) is larger in TS: c24-3793 (AGI $44,675) TC $600, TS $604.88;
c24-7808 (AGI $43,400) TC $200, TS $208.  In each the larger TS
credit leaves less tax for the nonrefundable child tax credit, so TS's
`v22` is smaller by about the same amount and `fiitax` is the same.
In c26 there are 106 such units, with a TS credit up to $59.25 larger.
There are many more in 2026 because the credit rate is above its 20%
minimum over a much wider AGI range.  In five of them the smaller
nonrefundable child tax credit makes TS's refundable credit (`actc`)
larger, so that `fiitax` is lower in TS: for example, c26-2250 (AGI
$92,400) TC `v24` $1,560 and `actc` $1,360.72, TS $1,578 and $1,378.72.

**Cause.**  IRC 21(a)(2) reduces the 35% credit rate by one
percentage point for each $2,000, or fraction thereof, by which AGI
exceeds $15,000, to no less than 20%.  TC rounds the excess up to a
multiple of $2,000; TS's default law phases the rate down by 0.0005%
per dollar of excess (a smoothed version of the statutory step, as in
cause 4), so for c24-7808 TS's rate is 35% - 14.2% = 20.8% rather
than 20%.  Beginning in 2026 the maximum rate is 50%, which falls to
35% as before and then, above AGI of $75,000 ($150,000 joint), to 20%
by one percentage point for each $2,000 ($4,000 joint), or fraction
thereof; TS smooths both of these phase-downs.

### 6. Itemizing when it does not change tax (convention)

**Nature.**  c24-6333, c25-5391, c26-1966, c26-6490, and c26-8631 have
itemized deductions larger than the standard deduction, but their tax
is zero either way (any taxable income left by the standard deduction
is qualified dividends taxed at 0%).  TC reports the standard deduction
(`v13`) and positive taxable income (`v18`); TS reports the itemized
deductions and lower (usually zero) taxable income.  Because the
standard deduction is added back for the AMT and the itemized
deductions are not, AMT income (`v26`) differs too.

**Cause.**  TC chooses the deduction that yields the lower tax and
takes the standard deduction when the tax is the same; TS itemizes
whenever itemized deductions exceed the standard deduction.  Neither
is an error, and the tax is the same.

### 7. Section 68 reduction does not apply to SALT (TS law specification)

**Nature.**  In 2,229 c26 units, all of which have property taxes and
income above the section 68 threshold, TC's section 68 reduction
is larger than TS's by up to $540.55 (2/37 of the deductible SALT,
which is at most $10,000 at these incomes).  So TC's itemized
deductions (`v17`) are smaller and its regular tax is up to $200
larger.  For example, c26-1753 (MFS, AGI $462,200, $5,000 of property
tax and $17,000 of other itemized deductions): TC reduces the $22,000
by 2/37 to $20,810.81, while TS reduces only the $17,000, giving
$21,081.08.  In 70 of these units TS's itemized deductions exceed the
standard deduction but TC's do not, so TC takes the standard deduction,
which accounts for all the `v13` differences other than the three of
cause 6 and for large `v26` differences.

**Cause.**  Beginning in 2026, IRC 68(a), as amended by section 70111 of
P.L. 119-21, reduces total itemized deductions, including the SALT
deduction, by 2/37 of the lesser of (1) those deductions or (2) taxable
income, increased by those deductions, in excess of the start of the
37% bracket.  TS's `item.yaml` has separate reduction rates for SALT and
for other itemized deductions, and sets the SALT rate
(`salt_limit_tax_value_rate`) to zero.  In addition, TS's `txbl_inc.py`
subtracts SALT from the income that is compared with the threshold when
computing the reduction of the other deductions.

### 8. MFS threshold of the section 68 reduction (TS parameter)

**Nature.**  In 177 MFS units in c26, TS's section 68 reduction is up to
$2,702.70 larger than it should be, so TC's `v17` is larger and its
regular tax is up to $945.95 smaller.  For example, c26-9427 (AGI
$368,800, $39,000 of itemized deductions and no SALT) has income below
the start of the 37% bracket: TC `v17` $39,000, TS $36,891.89.

**Cause.**  The 37% bracket for MFS filers starts at $384,350 in 2026,
which is one-half of the joint amount ($768,700).  TS's `item.yaml` sets
the MFS threshold (`limit_tax_value_thresh`) to one-half of the single
amount ($640,600 / 2 = $320,300).  TS's own MFS rate schedule uses the
correct $384,350.

### 9. Section 68 reduction and the QBI deduction (TC error)

**Nature.**  In 173 c26 units that itemize, have income above the
section 68 threshold, and have a QBI deduction of $400 (the new 2026
minimum), TC's `v17` is lower than it should be by at most $21.63 (2/37
of $400) and its regular tax is higher by at most $8.65.

**Cause.**  The income measure in IRC 68(a)(2) is net of the QBI
deduction.  TS subtracts it; TC's `ItemDed`, which runs before the QBI
deduction is computed, does not.  This is cause 4 in
[`../pe_taxsim/SUMMARY.md`](../pe_taxsim/SUMMARY.md).

### 10. Section 68 reduction and the AMT (TC error)

**Nature.**  In 2,225 c26 units that itemize and have a section 68
reduction, TC's AMT income (`v26`) is up to $4,054.06 higher than TS's.
No c26 unit owes AMT in either model, so this changes no tax.

**Cause.**  IRC 56(b)(1)(E) says that section 68 does not apply in
computing AMT income, so the reduction must be undone.  TS does that;
TC's `AMT` does not.  This is cause 5 in
[`../pe_taxsim/SUMMARY.md`](../pe_taxsim/SUMMARY.md).

### 11. Minimum QBI deduction (TS logic)

**Nature.**  In three b26 and seven c26 units TC's QBI deduction is the
$400 minimum and TS's is smaller.  Nine of them have QBI of exactly
$1,000: for example, b26-6000 (single, AGI $352,800) TC `qbid` $400, TS
$0, and b26-2025 (single, AGI $129,050) TC $400, TS $200.  The other,
c26-2188, has QBI of $12,000 and no taxable income: TC $400, TS $0.

**Cause.**  Beginning in 2026, IRC 199A(i) makes the deduction no less
than $400 for a taxpayer with at least $1,000 of QBI from active
businesses.  TS's `calc_qbi_ded` has two errors: it requires QBI of
more than $1,000 (although its own comment says "at least"), and it
applies the limit of 20% of taxable income after, rather than before,
the $400 minimum.


Errors found
------------

The comparison with tax-simulator-gpu found two TC errors, both of
which begin in 2026 and were also found by the `pe_taxsim` workflow:

- **TC**: cause 9 (the section 68 reduction ignores the QBI deduction).
- **TC**: cause 10 (the section 68 reduction is not undone for the AMT).

Causes 1-5, 7, 8, and 11 are TS modeling choices or errors, and cause 6
is an error in neither model.


Differences found with the R Tax-Simulator
------------------------------------------

Before tax-simulator-gpu replaced it, this workflow compared TC with
the R Tax-Simulator, whose indexed parameter values that differed
from the IRS and SSA published values were replaced by the published
values.  That comparison found one TC error and fifteen R
Tax-Simulator errors, all of which were fixed before the R
Tax-Simulator was replaced, and none of which occurs with the pinned
tax-simulator-gpu.

- **TC** (fixed in Tax-Calculator pull request 3222): childless MFS
  filers got the EITC, which IRC 32(d) as amended by ARPA 2021 allows
  an MFS filer only with a qualifying child.
- **TS parameter errors**: the 2025 standard deduction was the
  pre-OBBBA amount; the MFS additional standard deduction for the aged
  used the unmarried amount.
- **TS logic errors**:
  - the childless EITC of a joint couple counted only the earnings of
    a spouse aged 25-64;
  - the credit for other dependents was phased out separately from the
    CTC, so the $50 per $1,000 reduction was applied twice;
  - MFS filers aged 65 or older got the 2025 senior deduction;
  - the 2025 senior deduction was subtracted twice from the AMT income
    of nonitemizers;
  - qualified business income was not reduced by the deduction for
    one-half of self-employment tax;
  - preferential income was stacked above, rather than at the top of,
    taxable income;
  - the ACTC had no Social Security tax alternative for three or more
    children;
  - earned income for the CTC and EITC was not reduced by the
    deduction for one-half of self-employment tax;
  - the EITC phase-out was subtracted from the phase-in amount rather
    than from the maximum credit;
  - the AMT income of high-income MFS filers lacked the IRC 55(d)(2)
    increase;
  - the 2025 SALT limit of MFS filers was phased down at 30% rather
    than 15%;
  - the child care credit earned income limit was applied separately
    to young and older children;
  - the 2025 QBI deduction taxable income limit ignored the senior
    deduction.
