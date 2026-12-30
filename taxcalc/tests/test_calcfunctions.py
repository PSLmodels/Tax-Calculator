"""
Tests for Tax-Calculator calcfunctions.py logic.
"""
# CODING-STYLE CHECKS:
# pycodestyle test_calcfunctions.py
# pylint --disable=locally-disabled test_calcfunctions.py

# pylint: disable=too-many-lines

import os
import re
import ast
import numpy as np
import pytest
import pandas as pd
from taxcalc import Policy, Consumption, Records, Calculator, calcfunctions


class GetFuncDefs(ast.NodeVisitor):
    """
    Return information about each function defined in calcfunctions.py file.
    """
    def __init__(self):
        """
        GetFuncDefs class constructor
        """
        self.fname = ''
        self.fnames = []  # function name (fname) list
        self.fargs = {}  # lists of function arguments indexed by fname
        self.cvars = {}  # lists of calc vars in function indexed by fname
        self.rvars = {}  # lists of function return vars indexed by fname

    def visit_Module(self, node):  # pylint: disable=invalid-name
        """
        visit the specified Module node
        """
        self.generic_visit(node)
        return (self.fnames, self.fargs, self.cvars, self.rvars)

    def visit_FunctionDef(self, node):  # pylint: disable=invalid-name
        """
        visit the specified FunctionDef node
        """
        if node.name == 'SchXYZ':
            return  # skipping SchXYZ function that has multiple returns
        self.fname = node.name
        self.fnames.append(self.fname)
        self.fargs[self.fname] = []
        for anode in ast.iter_child_nodes(node.args):
            self.fargs[self.fname].append(anode.arg)
        self.cvars[self.fname] = []
        for bodynode in node.body:
            if isinstance(bodynode, ast.Return):
                continue  # skip function's Return node
            for bnode in ast.walk(bodynode):
                if isinstance(bnode, ast.Name):
                    if isinstance(bnode.ctx, ast.Store):
                        if bnode.id not in self.cvars[self.fname]:
                            self.cvars[self.fname].append(bnode.id)
        self.generic_visit(node)

    def visit_Return(self, node):  # pylint: disable=invalid-name
        """
        visit the specified Return node
        """
        if isinstance(node.value, ast.Tuple):
            self.rvars[self.fname] = [r_v.id for r_v in node.value.elts]
        elif isinstance(node.value, ast.BinOp):
            self.rvars[self.fname] = []  # no vars returned; only an expression
        else:
            self.rvars[self.fname] = [node.value.id]
        self.generic_visit(node)


@pytest.mark.calc_and_used_vars
def test_calc_and_used_vars(tests_path):
    """
    Runs two kinds of tests on variables used in the calcfunctions.py file:

    (1) Checks that each var in Records.CALCULATED_VARS is actually calculated

    If test (1) fails, a variable in Records.CALCULATED_VARS was not
    calculated in any function in the calcfunctions.py file.  With the
    exception of a few variables listed in this test, all
    Records.CALCULATED_VARS must be calculated in the calcfunctions.py file.

    (2) Check that each variable that is calculated in a function and
    returned by that function is an argument of that function.
    """
    # pylint: disable=too-many-locals
    funcpath = os.path.join(tests_path, '..', 'calcfunctions.py')
    with open(funcpath, 'r', encoding='utf-8') as funcfile:
        funcfile_text = funcfile.read()
    gfd = GetFuncDefs()
    fnames, fargs, cvars, rvars = gfd.visit(ast.parse(funcfile_text))
    # Test (1):
    # .. create set of vars that are actually calculated in calcfunctions.py
    all_cvars = set()
    for fname in fnames:
        all_cvars.update(set(cvars[fname]))
    # .. add to all_cvars set variables calculated in Records class
    all_cvars.update(set(['num', 'sep', 'exact', 'credit_claim_urn']))
    # .. add to all_cvars set variables calculated elsewhere
    all_cvars.update(set(['mtr_paytax', 'mtr_inctax']))
    all_cvars.update(set(['benefit_cost_total', 'benefit_value_total']))
    # .. check that each var in Records.CALCULATED_VARS is in the all_cvars set
    records_varinfo = Records(data=None)
    found_error1 = False
    if not records_varinfo.CALCULATED_VARS <= all_cvars:
        msg1 = ('all Records.CALCULATED_VARS not calculated '
                'in calcfunctions.py\n')
        for var in records_varinfo.CALCULATED_VARS - all_cvars:
            found_error1 = True
            msg1 += f'VAR NOT CALCULATED: {var}\n'
    # Test (2):
    faux_functions = ['EITCamount', 'SchXYZ', 'TopBracketBelow25',
                      'CTCNewAmount', 'BenefitPrograms']
    found_error2 = False
    msg2 = 'calculated & returned variables are not function arguments\n'
    for fname in fnames:
        if fname in faux_functions:
            continue  # because fname is not a genuine function
        crvars_set = set(cvars[fname]) & set(rvars[fname])
        if not crvars_set <= set(fargs[fname]):
            found_error2 = True
            for var in crvars_set - set(fargs[fname]):
                msg2 += f'FUNCTION,VARIABLE: {fname} {var}\n'
    # Report errors for the two tests:
    if found_error1 and found_error2:
        raise ValueError(f'{msg1}\n{msg2}')
    if found_error1:
        raise ValueError(msg1)
    if found_error2:
        raise ValueError(msg2)


def test_function_args_usage(tests_path):
    """
    Checks each function argument in calcfunctions.py for use in its
    function body.
    """
    funcfilename = os.path.join(tests_path, '..', 'calcfunctions.py')
    with open(funcfilename, 'r', encoding='utf-8') as funcfile:
        fcontent = funcfile.read()
    fcontent = re.sub('#.*', '', fcontent)  # remove all '#...' comments
    fcontent = re.sub('\n', ' ', fcontent)  # replace EOL character with space
    funcs = fcontent.split('def ')  # list of function text
    msg = 'FUNCTION ARGUMENT(S) NEVER USED:\n'
    found_error = False
    for func in funcs[1:]:  # skip first item in list, which is imports, etc.
        fcode = func.split('return ')[0]  # fcode is between def and return
        match = re.search(r'^(.+?)\((.*?)\):(.*)$', fcode)
        if match is None:
            msg = ('Could not find function name, arguments, '
                   'and code portions in the following text:\n')
            msg += '--------------------------------------------------------\n'
            msg += f'{fcode}\n'
            msg += '--------------------------------------------------------\n'
            raise ValueError(msg)
        fname = match.group(1)
        fargs = match.group(2).split(',')  # list of function arguments
        fbody = match.group(3)
        for farg in fargs:
            arg = farg.strip()
            if fbody.find(arg) < 0:
                found_error = True
                msg += f'FUNCTION,ARGUMENT= {fname} {arg}\n'
    if found_error:
        raise ValueError(msg)


# pylint: disable=invalid-name


# All the tests below (except the BenefitPrograms test, whose function
# takes a Calculator object as its only argument) call calcfunctions
# using the call_calcfunc fixture
# (defined in conftest.py), which supplies 2025 current-law values for
# every policy parameter argument and zero for every other argument not
# specified in the test.  Each expected value is derived, in a comment,
# from 2025 IRS form logic.  Functions that have no 2025 IRS form (because
# they implement reform-only or model-only constructs) are tested under
# 2025 current law (where they are inert) and under a hypothetical reform
# that changes only the reform-only parameters in 2025.


# ----------------------------------------------------------------------
# BenefitPrograms
# ----------------------------------------------------------------------


# BenefitPrograms is a model-only aggregator with no IRS form.  It takes
# a Calculator object as its only argument, so the test constructs a
# one-filing-unit 2025 Calculator object (without extrapolating the
# input data) and calls the function directly.  Under 2025 current law
# no program is repealed and every BEN_*_value consumption parameter is
# 1.0, so the consumption value equals the government cost.  The
# returned tuple is (benefit_cost_total, benefit_value_total).
BEN_AMOUNTS = {
    'housing_ben': 1000., 'ssi_ben': 2000., 'snap_ben': 3000.,
    'tanf_ben': 300., 'vet_ben': 500., 'wic_ben': 600.,
    'mcare_ben': 7000., 'mcaid_ben': 8000., 'e02400': 9000.,
    'e02300': 1100., 'ubi': 1200., 'other_ben': 1300.,
}  # these amounts sum to 35000
BEN_REPEAL_REFORM = {
    'BEN_snap_repeal': {2025: True},
    'BEN_mcaid_repeal': {2025: True},
    'BEN_oasdi_repeal': {2025: True},
}
BEN_VALUE_REVISION = {
    'BEN_housing_value': {2025: 0.5},
    'BEN_mcare_value': {2025: 0.25},
    'BEN_mcaid_value': {2025: 0.75},
}


@pytest.mark.parametrize('reform, revision, expected', [
    # 2025 current law: cost and value both equal the sum of all benefits
    pytest.param(None, None, (35000., 35000.), id='current law'),
    # repealed SNAP, Medicaid, and OASDI benefits are excluded from both
    # totals: 35000 - (3000 + 8000 + 9000)
    pytest.param(BEN_REPEAL_REFORM, None, (15000., 15000.),
                 id='repeal programs'),
    # in-kind benefits are weighted by their consumption value, so value
    # is 35000 - (1 - 0.5) * 1000 - (1 - 0.25) * 7000 - (1 - 0.75) * 8000
    pytest.param(None, BEN_VALUE_REVISION, (35000., 27250.),
                 id='consumption value'),
    # both: cost = 15000 and value is
    # 15000 - (1 - 0.5) * 1000 - (1 - 0.25) * 7000
    pytest.param(BEN_REPEAL_REFORM, BEN_VALUE_REVISION, (15000., 9250.),
                 id='repeal programs and consumption value'),
])
def test_BenefitPrograms(reform, revision, expected):
    """
    Tests the BenefitPrograms function
    """
    pol = Policy()
    if reform:
        pol.implement_reform(reform)
    pol.set_year(2025)
    con = Consumption()
    if revision:
        con.update_consumption(revision)
    idata = {'RECID': [1], 'MARS': [1]}
    idata.update({name: [amt] for name, amt in BEN_AMOUNTS.items()
                  if name != 'ubi'})
    recs = Records(data=pd.DataFrame(idata), start_year=2025,
                   gfactors=None, weights=None)
    calc = Calculator(policy=pol, records=recs, consumption=con,
                      sync_years=False)
    calc.array('ubi', np.array([BEN_AMOUNTS['ubi']]))
    calcfunctions.BenefitPrograms(calc)
    actual = (calc.array('benefit_cost_total')[0],
              calc.array('benefit_value_total')[0])
    assert np.allclose(actual, expected), f'{actual} != {expected}'
    # each repealed program's benefit array is zeroed
    for name in ('snap_ben', 'mcaid_ben', 'e02400'):
        amount = 0. if reform else BEN_AMOUNTS[name]
        assert np.allclose(calc.array(name), amount)


# ----------------------------------------------------------------------
# EI_PayrollTax
# ----------------------------------------------------------------------


# EI_PayrollTax test cases use 2025 current-law values: OASDI maximum
# taxable earnings SS_Earnings_c = 176100, combined OASDI rate
# 0.124 = 2 * 0.062, and combined HI rate 0.029 = 2 * 0.0145.  The 2025
# Sch SE line 4a multiplier is 1 - 0.5 * (0.124 + 0.029) = 0.9235.
# W-2 box 3 and box 5 wages include elective deferrals, so wages subject
# to FICA are e00200p + pencon_p.  The returned tuple is
# (sey, payrolltax, ptax_er_p, ptax_er_s, ptax_was, setax, c03260,
#  ptax_oasdi, earned, earned_p, earned_s).


@pytest.mark.parametrize('rvars, expected', [
    # wages 50000 plus deferrals 5000 = FICA wages 55000:
    # OASDI 0.124 * 55000 = 6820; HI 0.029 * 55000 = 1595;
    # employer share 0.062 * 55000 + 0.0145 * 55000 = 4207.5
    pytest.param({'e00200p': 50000., 'pencon_p': 5000.},
                 (0., 8415., 4207.5, 0., 8415., 0., 0., 6820.,
                  50000., 50000., 0.),
                 id='wages'),
    # FICA wages 200000 above the wage base:
    # OASDI 0.124 * 176100 = 21836.4; HI 0.029 * 200000 = 5800;
    # employer share 0.062 * 176100 + 0.0145 * 200000 = 13818.2
    pytest.param({'e00200p': 200000.},
                 (0., 27636.4, 13818.2, 0., 27636.4, 0., 0., 21836.4,
                  200000., 200000., 0.),
                 id='wages above base'),
    # Sch SE: line 4a = 0.9235 * 100000 = 92350;
    # line 10 = 0.124 * 92350 = 11451.4; line 11 = 0.029 * 92350 =
    # 2678.15; line 12 = 14129.55; line 13 = 0.5 * 14129.55 = 7064.775;
    # earned = 100000 - 7064.775
    pytest.param({'e00900p': 100000.},
                 (100000., 0., 0., 0., 0., 14129.55, 7064.775, 11451.4,
                  92935.225, 92935.225, 0.),
                 id='self-employment'),
    # FICA wages 150000 and Sch C 50000: Sch SE line 4a = 46175;
    # line 9 = 176100 - 150000 = 26100; line 10 = 0.124 * 26100 =
    # 3236.4; line 11 = 0.029 * 46175 = 1339.075; line 12 = 4575.475;
    # line 13 = 2287.7375; wage FICA = 0.153 * 150000 = 22950;
    # employer share = 0.0765 * 150000 = 11475;
    # OASDI = 0.124 * 150000 + 3236.4 = 21836.4
    pytest.param({'e00200p': 150000., 'e00900p': 50000.},
                 (50000., 22950., 11475., 0., 22950., 4575.475, 2287.7375,
                  21836.4, 197712.2625, 197712.2625, 0.),
                 id='wages and self-employment'),
    # joint: taxpayer wages 100000; spouse wages 80000 and Sch C 20000:
    # wage FICA = 0.153 * 180000 = 27540; employer shares are
    # 0.0765 * 100000 = 7650 and 0.0765 * 80000 = 6120;
    # spouse Sch SE line 4a = 18470; line 9 = 96100 is not binding;
    # line 10 = 0.124 * 18470 = 2290.28; line 11 = 0.029 * 18470 =
    # 535.63; line 12 = 2825.91; line 13 = 1412.955;
    # OASDI = 0.124 * 180000 + 2290.28 = 24610.28
    pytest.param({'e00200p': 100000., 'e00200s': 80000.,
                  'e00900s': 20000.},
                 (20000., 27540., 7650., 6120., 27540., 2825.91, 1412.955,
                  24610.28, 198587.045, 100000., 98587.045),
                 id='joint wages and spouse self-employment'),
    # each spouse files a separate Sch SE, so the spouse Sch C loss does
    # not reduce the taxpayer SE tax: taxpayer line 4a = 46175;
    # line 10 = 5725.7; line 11 = 1339.075; line 12 = 7064.775;
    # line 13 = 3532.3875; earned = 40000 - 3532.3875
    pytest.param({'e00900p': 50000., 'e00900s': -10000.},
                 (40000., 0., 0., 0., 0., 7064.775, 3532.3875, 5725.7,
                  36467.6125, 46467.6125, 0.),
                 id='spouse self-employment loss'),
    # each spouse files a separate Sch SE, so the line 4c $400 floor
    # applies per spouse: taxpayer line 4c = 0.9235 * 400 = 369.4 and
    # spouse line 4c = 0.9235 * 300 = 277.05 are each below $400, so
    # neither owes SE tax even though their sum exceeds $400
    pytest.param({'e00900p': 400., 'e00900s': 300.},
                 (700., 0., 0., 0., 0., 0., 0., 0.,
                  700., 400., 300.),
                 id='both spouses below floor'),
    # only the taxpayer owes: taxpayer line 4c = 9235;
    # line 10 = 0.124 * 9235 = 1145.14; line 11 = 0.029 * 9235 =
    # 267.815; line 12 = 1412.955; line 13 = 706.4775;
    # spouse line 4c = 277.05 is below $400
    pytest.param({'e00900p': 10000., 'e00900s': 300.},
                 (10300., 0., 0., 0., 0., 1412.955, 706.4775, 1145.14,
                  9593.5225, 9293.5225, 300.),
                 id='one spouse below floor'),
    # a line 4c amount of exactly $400 is not less than $400:
    # line 10 = 0.124 * 400 = 49.6; line 11 = 0.029 * 400 = 11.6;
    # line 12 = 61.2; line 13 = 30.6
    pytest.param({'e00900p': 400. / 0.9235},
                 (400. / 0.9235, 0., 0., 0., 0., 61.2, 30.6, 49.6,
                  400. / 0.9235 - 30.6, 400. / 0.9235 - 30.6, 0.),
                 id='line 4c at floor'),
])
def test_EI_PayrollTax(call_calcfunc, rvars, expected):
    """
    Tests the EI_PayrollTax function against 2025 FICA and Sch SE logic
    """
    actual = call_calcfunc('EI_PayrollTax', **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# Adj
# ----------------------------------------------------------------------


# Adj test cases use 2025 current law, under which every modeled
# 2025 Sch 1 Part II adjustment is fully deductible (its haircut is
# zero), except that alimony paid (line 19a) is not deductible for
# post-2018 divorce instruments, which the model treats as applying to
# all filers (ALD_AlimonyPaid_hc is one).  The legacy tuition-and-fees
# and domestic-production deductions are also not deductible (their
# haircuts are one).  The returned value is c02900 (Sch 1 line 26).
ADJ_SCH1_ITEMS = {
    'e03220': 300.,    # Sch 1 line 11
    'e03290': 4000.,   # Sch 1 line 13
    'c03260': 2000.,   # Sch 1 line 15
    'e03300': 6000.,   # Sch 1 line 16
    'e03270': 5000.,   # Sch 1 line 17
    'e03400': 100.,    # Sch 1 line 18
    'e03150': 7000.,   # Sch 1 line 20
    'e03210': 2500.,   # Sch 1 line 21
}  # these amounts sum to 26900
ADJ_LEGACY_ITEMS = {'e03500': 10000., 'e03230': 4000., 'e03240': 5000.}
ADJ_HAIRCUT_REFORM = {
    'ALD_IRAContributions_hc': {2025: 0.5},
    'ALD_StudentLoan_hc': {2025: 1.0},
}
ADJ_RESTORE_REFORM = {
    'ALD_AlimonyPaid_hc': {2025: 0.0},
    'ALD_Tuition_hc': {2025: 0.0},
}


@pytest.mark.parametrize('reform, rvars, expected', [
    # Sch 1 line 26 = sum of lines 11 through 21 (excluding line 19a)
    pytest.param(None, ADJ_SCH1_ITEMS, 26900., id='sch 1 items'),
    # alimony paid, tuition and fees, and domestic production are not
    # deductible under 2025 current law
    pytest.param(None, ADJ_LEGACY_ITEMS, 0., id='legacy items'),
    # all items together: legacy items add nothing to 26900
    pytest.param(None, {**ADJ_SCH1_ITEMS, **ADJ_LEGACY_ITEMS}, 26900.,
                 id='all items'),
    # reform: 26900 - 0.5 * 7000 - 1.0 * 2500; the deductible part of
    # self-employment tax (c03260) is not subject to a haircut
    pytest.param(ADJ_HAIRCUT_REFORM, ADJ_SCH1_ITEMS, 20900.,
                 id='reform haircuts'),
    # reform restoring the alimony and tuition deductions: 10000 + 4000,
    # while the domestic production deduction remains not deductible
    pytest.param(ADJ_RESTORE_REFORM, ADJ_LEGACY_ITEMS, 14000.,
                 id='reform restore legacy items'),
])
def test_Adj(call_calcfunc, reform, rvars, expected):
    """
    Tests the Adj function against 2025 Sch 1 Part II logic
    """
    actual = call_calcfunc('Adj', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# CapGainsLoss
# ----------------------------------------------------------------------


# CapGainsLoss test cases use the 2025 current-law capital loss
# limitation, which matches 2025 Sch D line 21: 3000 (1500 when married
# filing separately).  The returned tuple is (c23650, c01000), the net
# gain or loss before and after that limit.


@pytest.mark.parametrize('rvars, expected', [
    # net gain: Sch D line 21 leaves it unchanged
    pytest.param({'MARS': 1, 'p22250': 1000., 'p23250': 4000.},
                 (5000., 5000.), id='net gain'),
    # net loss below the limit: deducted in full
    pytest.param({'MARS': 1, 'p22250': -1000., 'p23250': -500.},
                 (-1500., -1500.), id='loss under cap'),
    # net loss exactly at the 3000 limit: still deducted in full
    pytest.param({'MARS': 1, 'p22250': -2000., 'p23250': -1000.},
                 (-3000., -3000.), id='loss at cap'),
    # net loss above the limit: limited to 3000
    pytest.param({'MARS': 1, 'p22250': -5000., 'p23250': -3000.},
                 (-8000., -3000.), id='loss over cap'),
    # the same loss when married filing separately: limited to 1500
    pytest.param({'MARS': 3, 'p22250': -5000., 'p23250': -3000.},
                 (-8000., -1500.), id='loss over cap MFS'),
    # net loss exactly at the 1500 married-filing-separately limit
    pytest.param({'MARS': 3, 'p22250': -1000., 'p23250': -500.},
                 (-1500., -1500.), id='loss at cap MFS'),
    # Sch D line 16: short-term loss netted against long-term gain
    pytest.param({'MARS': 1, 'p22250': -10000., 'p23250': 4000.},
                 (-6000., -3000.), id='ST loss vs LT gain'),
    # Sch D line 16: long-term loss netted against short-term gain
    pytest.param({'MARS': 1, 'p22250': 4000., 'p23250': -10000.},
                 (-6000., -3000.), id='LT loss vs ST gain'),
])
def test_CapGainsLoss(call_calcfunc, rvars, expected):
    """
    Tests the CapGainsLoss function against 2025 Sch D logic: the
    Part III netting of short-term and long-term gains and losses
    (line 16) and the MARS-indexed limit on a net loss (line 21)
    """
    actual = call_calcfunc('CapGainsLoss', **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# AGIIncome
# ----------------------------------------------------------------------


# AGIIncome test cases use 2025 current law, under which alimony
# received is not income (AlimonyReceived_frac_in_AGI is zero) and the
# combined Sch C and Sch E loss is limited by the excess business loss
# limitation (Form 461 line 15): 313000 (626000 when married filing
# jointly or as a surviving spouse).  The reform-only QDCG exclusion is
# inert under current law.  The returned tuple
# is (ymod, ymod1, invinc_agi_ec), where ymod1 is the sum of the Form
# 1040 income lines (other than taxable social security) and Sch 1
# Part I, and ymod is the Pub. 915 worksheet line 7 modified AGI used
# to compute taxable social security benefits.
AGIINC_ITEMS = {
    'e00200': 50000.,  # Form 1040 line 1
    'e00300': 1000.,   # Form 1040 line 2b
    'e00600': 2000.,   # Form 1040 line 3b
    'e01400': 4000.,   # Form 1040 line 4b
    'e01700': 6000.,   # Form 1040 line 5b
    'c01000': 3000.,   # Form 1040 line 7 (from Sch D)
    'e01100': 500.,    # Form 1040 line 7 (no Sch D required)
    'e00700': 700.,    # Sch 1 line 1
    'e00900': 10000.,  # Sch 1 line 3
    'e01200': 300.,    # Sch 1 line 4
    'e02000': 5000.,   # Sch 1 line 5
    'e02100': 1500.,   # Sch 1 line 6
    'e02300': 2000.,   # Sch 1 line 7
}  # these amounts sum to 86000
ALIMONY_REFORM = {'AlimonyReceived_frac_in_AGI': {2025: 1.0}}
QDCG_EXCLUSION_REFORM = {
    'CG_nodiff': {2025: True},
    'CG_ec': {2025: 5000},
    'CG_reinvest_ec_rt': {2025: 0.5},
}
QDCG_ITEMS = {
    'e00600': 4000.,   # Form 1040 line 3b
    'e00650': 4000.,   # Form 1040 line 3a
    'c01000': 6000.,   # Form 1040 line 7
}  # QDCG is 4000 + 6000 = 10000


@pytest.mark.parametrize('reform, rvars, expected', [
    # sum of Form 1040 and Sch 1 Part I income items
    pytest.param(None, {'MARS': 1, **AGIINC_ITEMS},
                 (86000., 86000., 0.), id='income items'),
    # alimony received (Sch 1 line 2a) is not income under current law
    pytest.param(None, {'MARS': 1, 'e00800': 12000.},
                 (0., 0., 0.), id='alimony received'),
    # a Sch D loss after the line 21 limit reduces income: 40000 - 3000
    pytest.param(None, {'MARS': 1, 'e00200': 40000., 'c01000': -3000.},
                 (37000., 37000., 0.), id='capital loss'),
    # combined Sch C and Sch E loss is limited to 313000:
    # 600000 - 313000
    pytest.param(None, {'MARS': 1, 'e00200': 600000., 'e00900': -400000.,
                        'e02000': -100000.},
                 (287000., 287000., 0.), id='business loss over cap'),
    # the same loss when married filing jointly is under the 626000
    # limit: 600000 - 500000
    pytest.param(None, {'MARS': 2, 'e00200': 600000., 'e00900': -400000.,
                        'e02000': -100000.},
                 (100000., 100000., 0.), id='business loss under cap MFJ'),
    # Pub. 915 worksheet line 7: 30000 + 2000 + 0.5 * 20000 - 3000
    pytest.param(None, {'MARS': 1, 'e00200': 30000., 'e00400': 2000.,
                        'e02400': 20000., 'c02900': 3000.},
                 (39000., 30000., 0.), id='social security modagi'),
    # Pub. 915 worksheet line 6 excludes the student loan interest
    # deduction (Sch 1 line 21), so the 2500 that Adj included in
    # c02900 is added back; the tuition-and-fees deduction was not
    # deductible and so is not added back: 30000 - 2500 + 2500
    pytest.param(None, {'MARS': 1, 'e00200': 30000., 'e03210': 2500.,
                        'e03230': 4000., 'c02900': 2500.},
                 (30000., 30000., 0.), id='student loan add-back'),
    # reform restoring alimony received as income: 12000
    pytest.param(ALIMONY_REFORM, {'MARS': 1, 'e00800': 12000.},
                 (12000., 12000., 0.), id='reform alimony received'),
    # reform excluding QDCG when it is taxed at ordinary rates: the
    # exclusion is 5000 + 0.5 * (10000 - 5000) = 7500, so ymod1 is
    # 50000 + 4000 + 6000 - 7500
    pytest.param(QDCG_EXCLUSION_REFORM,
                 {'MARS': 1, 'e00200': 50000., **QDCG_ITEMS},
                 (52500., 52500., 7500.), id='reform qdcg exclusion'),
    # QDCG exclusion reform: ymod1 cannot be negative after the
    # exclusion: max(0, 5000 - 10000 + 4000 + 6000 - 7500)
    pytest.param(QDCG_EXCLUSION_REFORM,
                 {'MARS': 1, 'e00200': 5000., 'e00900': -10000.,
                  **QDCG_ITEMS},
                 (0., 0., 7500.), id='reform qdcg exclusion floor'),
])
def test_AGIIncome(call_calcfunc, reform, rvars, expected):
    """
    Tests the AGIIncome function against 2025 Form 1040, Sch 1 Part I,
    and Pub. 915 worksheet logic
    """
    actual = call_calcfunc('AGIIncome', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# SSBenefits
# ----------------------------------------------------------------------


# SSBenefits test cases use 2025 current-law values, which match the
# 2025 Social Security Benefits Worksheet in the Form 1040 instructions
# (also in Pub. 915): a line 8 base amount of 25000 (32000 when married
# filing jointly), a line 10 amount of 9000 (12000 when married filing
# jointly), a first-tier rate of 0.50 (lines 13 and 14), and a
# second-tier rate of 0.85 (lines 15 and 17).  The model treats every
# married-filing-separately filer as having lived apart from their
# spouse all year, so MARS 3 uses the single base amounts.  The ymod
# argument is worksheet line 7 and e02400 is worksheet line 1.  The
# returned value is c02500 (Form 1040 line 6b, worksheet line 18).
SS_ALL_IN_AGI_REFORM = {'SS_all_in_agi': {2025: True}}


@pytest.mark.parametrize('reform, rvars, expected', [
    # line 9 is negative: 20000 - 25000, so no benefits are taxable
    pytest.param(None, {'MARS': 1, 'ymod': 20000., 'e02400': 15000.},
                 0., id='below base'),
    # line 9 is zero: 25000 - 25000, so no benefits are taxable
    pytest.param(None, {'MARS': 1, 'ymod': 25000., 'e02400': 15000.},
                 0., id='at base'),
    # line 11 is zero: line 12 = 5000; line 13 = 0.5 * 5000;
    # line 14 = min(0.5 * 20000, 2500)
    pytest.param(None, {'MARS': 1, 'ymod': 30000., 'e02400': 20000.},
                 2500., id='first tier'),
    # line 11 is zero: line 12 = 8000; line 13 = 0.5 * 8000;
    # line 14 = min(0.5 * 4000, 4000)
    pytest.param(None, {'MARS': 1, 'ymod': 33000., 'e02400': 4000.},
                 2000., id='first tier benefit limit'),
    # line 11 = 25000 - 9000 = 16000; line 12 = 9000;
    # line 14 = min(0.5 * 30000, 0.5 * 9000) = 4500;
    # line 16 = 0.85 * 16000 + 4500 = 18100; line 17 = 0.85 * 30000;
    # line 18 = min(18100, 25500)
    pytest.param(None, {'MARS': 1, 'ymod': 50000., 'e02400': 30000.},
                 18100., id='second tier'),
    # line 11 = 75000 - 9000 = 66000; line 12 = 9000;
    # line 14 = min(0.5 * 20000, 0.5 * 9000) = 4500;
    # line 16 = 0.85 * 66000 + 4500 = 60600; line 17 = 0.85 * 20000;
    # line 18 = min(60600, 17000)
    pytest.param(None, {'MARS': 1, 'ymod': 100000., 'e02400': 20000.},
                 17000., id='second tier 85 percent limit'),
    # line 11 is zero: line 12 = 40000 - 32000 = 8000;
    # line 14 = min(0.5 * 30000, 0.5 * 8000)
    pytest.param(None, {'MARS': 2, 'ymod': 40000., 'e02400': 30000.},
                 4000., id='first tier MFJ'),
    # line 11 = 28000 - 12000 = 16000; line 12 = 12000;
    # line 14 = min(0.5 * 40000, 0.5 * 12000) = 6000;
    # line 16 = 0.85 * 16000 + 6000 = 19600; line 17 = 0.85 * 40000;
    # line 18 = min(19600, 34000)
    pytest.param(None, {'MARS': 2, 'ymod': 60000., 'e02400': 40000.},
                 19600., id='second tier MFJ'),
    # married filing separately and lived apart all year uses the single
    # amounts: line 12 = 30000 - 25000; line 14 = min(0.5 * 10000, 2500)
    pytest.param(None, {'MARS': 3, 'ymod': 30000., 'e02400': 10000.},
                 2500., id='first tier MFS'),
    # head of household uses the single amounts: line 11 = 16000;
    # line 16 = 0.85 * 16000 + 0.5 * 9000 = 18100;
    # line 18 = min(18100, 0.85 * 30000)
    pytest.param(None, {'MARS': 4, 'ymod': 50000., 'e02400': 30000.},
                 18100., id='second tier HOH'),
    # reform including all benefits in AGI, regardless of ymod
    pytest.param(SS_ALL_IN_AGI_REFORM,
                 {'MARS': 1, 'ymod': 10000., 'e02400': 20000.},
                 20000., id='reform all in AGI'),
])
def test_SSBenefits(call_calcfunc, reform, rvars, expected):
    """
    Tests the SSBenefits function against 2025 Social Security Benefits
    Worksheet logic
    """
    actual = call_calcfunc('SSBenefits', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# UBI
# ----------------------------------------------------------------------


# UBI is a reform-only construct with no IRS form; its per-person benefit
# parameters (UBI_u18, UBI_1820, UBI_21) and its AGI exclusion rate
# (UBI_ecrt) are all zero under 2025 current law.  The returned tuple is
# (ubi, taxable_ubi, nontaxable_ubi).
UBI_REFORM = {
    'UBI_u18': {2025: 1000},
    'UBI_1820': {2025: 2000},
    'UBI_21': {2025: 3000},
}
UBI_EXCLUSION_REFORM = {**UBI_REFORM, 'UBI_ecrt': {2025: 0.25}}
UBI_PEOPLE = {'nu18': 2, 'n1820': 1, 'n21': 2}


@pytest.mark.parametrize('reform, rvars, expected', [
    # 2025 current law: no UBI regardless of family composition
    pytest.param(None, UBI_PEOPLE, (0., 0., 0.), id='current law'),
    # reform with no people: no UBI
    pytest.param(UBI_REFORM, {}, (0., 0., 0.), id='reform no people'),
    # reform: 2 * 1000 + 1 * 2000 + 2 * 3000, all of which is taxable
    pytest.param(UBI_REFORM, UBI_PEOPLE, (10000., 10000., 0.),
                 id='reform fully taxable'),
    # reform: 10000 with 0.25 excluded from AGI:
    # taxable = 0.75 * 10000; nontaxable = 10000 - 7500
    pytest.param(UBI_EXCLUSION_REFORM, UBI_PEOPLE, (10000., 7500., 2500.),
                 id='reform partial exclusion'),
    # reform: 10000 fully excluded from AGI
    pytest.param({**UBI_REFORM, 'UBI_ecrt': {2025: 1.0}}, UBI_PEOPLE,
                 (10000., 0., 10000.), id='reform full exclusion'),
])
def test_UBI(call_calcfunc, reform, rvars, expected):
    """
    Tests the UBI function
    """
    actual = call_calcfunc('UBI', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# AGI
# ----------------------------------------------------------------------


# AGI test cases use 2025 current law, under which unemployment
# compensation is fully taxable and there are no personal exemptions
# (II_em is zero).  The returned tuple is (c00100, pre_c04600, c04600).
UI_EXCLUSION_REFORM = {
    'UI_em': {2025: 10200},
    'UI_thd': {2025: [150000, 150000, 150000, 150000, 150000]},
}
EXEMPTION_REFORM = {
    'II_em': {2025: 5000},
    'II_em_ps': {2025: [250000, 300000, 150000, 275000, 300000]},
}
EXEMPTION_NU18_REFORM = {**EXEMPTION_REFORM, 'II_no_em_nu18': {2025: True}}


@pytest.mark.parametrize('reform, rvars, expected', [
    # Form 1040 line 11 = line 9 - line 10
    pytest.param(None,
                 {'MARS': 1, 'ymod1': 60000., 'c02900': 5000.},
                 (55000., 0., 0.), id='adjustments'),
    # taxable social security (line 6b) is part of line 9:
    # 60000 + 10000 - 5000
    pytest.param(None,
                 {'MARS': 1, 'ymod1': 60000., 'c02500': 10000.,
                  'c02900': 5000.},
                 (65000., 0., 0.), id='taxable social security'),
    # unemployment compensation (Sch 1 line 7) is fully taxable
    pytest.param(None,
                 {'MARS': 1, 'ymod1': 30000., 'e02300': 10000.},
                 (30000., 0., 0.), id='unemployment compensation'),
    # no personal exemptions under 2025 current law
    pytest.param(None,
                 {'MARS': 2, 'XTOT': 4, 'ymod1': 100000.},
                 (100000., 0., 0.), id='no exemptions'),
    # 2020-style UI exclusion reform: 40000 - min(15000, 10200)
    pytest.param(UI_EXCLUSION_REFORM,
                 {'MARS': 1, 'ymod1': 40000., 'e02300': 15000.},
                 (29800., 0., 0.), id='reform UI exclusion'),
    # UI exclusion reform: 170000 - 15000 is above 150000
    pytest.param(UI_EXCLUSION_REFORM,
                 {'MARS': 1, 'ymod1': 170000., 'e02300': 15000.},
                 (170000., 0., 0.), id='reform UI exclusion above thd'),
    # pre-TCJA exemption reform: 4 * 5000 below the phase-out start
    pytest.param(EXEMPTION_REFORM,
                 {'MARS': 2, 'XTOT': 4, 'ymod1': 100000.},
                 (100000., 20000., 20000.), id='reform exemptions'),
    # exemption reform without exemptions for the 2 dependents under
    # age 18: (4 - 2) * 5000
    pytest.param(EXEMPTION_NU18_REFORM,
                 {'MARS': 2, 'XTOT': 4, 'nu18': 2, 'ymod1': 100000.},
                 (100000., 10000., 10000.),
                 id='reform no exemptions under 18'),
    # exemption reform, pre-TCJA exemptions worksheet: line 5 = 21000;
    # line 6 = ceil(21000 / 2500) = 9; line 7 = 0.02 * 9 = 0.18;
    # 20000 * (1 - 0.18)
    pytest.param(EXEMPTION_REFORM,
                 {'MARS': 2, 'XTOT': 4, 'ymod1': 321000., 'exact': 1},
                 (321000., 20000., 16400.), id='reform exemptions exact'),
    # exemption reform, smoothed: 20000 * (1 - 0.02 * 21000 / 2500)
    pytest.param(EXEMPTION_REFORM,
                 {'MARS': 2, 'XTOT': 4, 'ymod1': 321000.},
                 (321000., 20000., 16640.),
                 id='reform exemptions smoothed'),
    # exemption reform: dependent filers get no exemptions
    pytest.param(EXEMPTION_REFORM,
                 {'MARS': 1, 'XTOT': 1, 'DSI': 1, 'ymod1': 10000.},
                 (10000., 0., 0.), id='reform dependent'),
])
def test_AGI(call_calcfunc, reform, rvars, expected):
    """
    Tests the AGI function against 2025 Form 1040 line 11 logic
    """
    actual = call_calcfunc('AGI', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# MiscDed
# ----------------------------------------------------------------------


# MiscDed test cases use the 2025 current-law values, which match the
# 2025 Schedule 1-A:
#   Part II tips: 25000 cap, reduced by 100 per 1000 of MAGI above
#     150000 (300000 when married filing jointly);
#   Part III overtime: 12500 cap (25000 when married filing jointly),
#     reduced by 100 per 1000 of MAGI above 150000 (300000 MFJ);
#   Part IV car loan interest: 10000 cap, reduced by 200 per 1000 of
#     MAGI above 100000 (200000 when married filing jointly);
#   Part V seniors: 6000 per person aged 65 or older, reduced by
#     6 percent of MAGI above 75000 (150000 when married filing jointly).
# Married filers must file jointly to claim the Part II, III, and V
# deductions.  The exact flag selects the form's whole-step phase-out
# rounding.  The returned tuple is (senior_deduction,
# overtime_income_deduction, tip_income_deduction,
# auto_loan_interest_deduction).


@pytest.mark.parametrize('rvars, expected', [
    # Part V: MAGI below 75000
    pytest.param({'MARS': 1, 'age_head': 66, 'c00100': 60000.},
                 (6000., 0., 0., 0.), id='senior'),
    # Part V: 6000 - 0.06 * (100000 - 75000)
    pytest.param({'MARS': 1, 'age_head': 66, 'c00100': 100000.},
                 (4500., 0., 0., 0.), id='senior phase-out'),
    # Part V: 2 * (6000 - 0.06 * (180000 - 150000))
    pytest.param({'MARS': 2, 'age_head': 66, 'age_spouse': 65,
                  'c00100': 180000.},
                 (8400., 0., 0., 0.), id='two seniors phase-out'),
    # Part V: only the spouse aged 65 or older qualifies
    pytest.param({'MARS': 2, 'age_head': 60, 'age_spouse': 66,
                  'c00100': 100000.},
                 (6000., 0., 0., 0.), id='one senior joint'),
    # Part V: 6000 - 0.06 * (200000 - 75000) < 0
    pytest.param({'MARS': 4, 'age_head': 70, 'c00100': 200000.},
                 (0., 0., 0., 0.), id='senior phased out'),
    # Part V: married filing separately cannot claim
    pytest.param({'MARS': 3, 'age_head': 66, 'c00100': 50000.},
                 (0., 0., 0., 0.), id='senior separate'),
    # Part II: min(30000, 25000)
    pytest.param({'MARS': 1, 'c00100': 100000., 'tip_income': 30000.},
                 (0., 0., 25000., 0.), id='tips'),
    # Part II: floor(10500 / 1000) = 10 steps; 25000 - 10 * 100
    pytest.param({'MARS': 1, 'c00100': 160500., 'tip_income': 30000.,
                  'exact': 1},
                 (0., 0., 24000., 0.), id='tips phase-out exact'),
    # Part II smoothed: 25000 - 0.1 * 10500
    pytest.param({'MARS': 1, 'c00100': 160500., 'tip_income': 30000.},
                 (0., 0., 23950., 0.), id='tips phase-out smoothed'),
    # Part II: married filing separately cannot claim
    pytest.param({'MARS': 3, 'c00100': 50000., 'tip_income': 10000.},
                 (0., 0., 0., 0.), id='tips separate'),
    # Part III: min(20000, 12500)
    pytest.param({'MARS': 1, 'c00100': 100000.,
                  'overtime_income': 20000.},
                 (0., 12500., 0., 0.), id='overtime'),
    # Part III: floor(10500 / 1000) = 10 steps; 12500 - 10 * 100
    pytest.param({'MARS': 1, 'c00100': 160500.,
                  'overtime_income': 20000., 'exact': 1},
                 (0., 11500., 0., 0.), id='overtime phase-out exact'),
    # Part III and Part II joint: overtime min(30000, 25000) and tips
    # min(30000, 25000), each reduced by 0.1 * (320000 - 300000)
    pytest.param({'MARS': 2, 'c00100': 320000.,
                  'overtime_income': 30000., 'tip_income': 30000.},
                 (0., 23000., 23000., 0.), id='overtime and tips joint'),
    # Part III: married filing separately cannot claim
    pytest.param({'MARS': 3, 'c00100': 50000.,
                  'overtime_income': 10000.},
                 (0., 0., 0., 0.), id='overtime separate'),
    # Part IV: min(12000, 10000)
    pytest.param({'MARS': 1, 'c00100': 50000.,
                  'auto_loan_interest': 12000.},
                 (0., 0., 0., 10000.), id='car loan interest'),
    # Part IV: ceil(20500 / 1000) = 21 steps; 10000 - 21 * 200
    pytest.param({'MARS': 1, 'c00100': 120500.,
                  'auto_loan_interest': 12000., 'exact': 1},
                 (0., 0., 0., 5800.), id='car loan phase-out exact'),
    # Part IV smoothed: 10000 - 0.2 * 20500
    pytest.param({'MARS': 1, 'c00100': 120500.,
                  'auto_loan_interest': 12000.},
                 (0., 0., 0., 5900.), id='car loan phase-out smoothed'),
    # Part IV: married filing separately can claim
    pytest.param({'MARS': 3, 'c00100': 60000.,
                  'auto_loan_interest': 3000.},
                 (0., 0., 0., 3000.), id='car loan separate'),
    # Part IV: 10000 - 0.2 * (320000 - 200000) < 0
    pytest.param({'MARS': 2, 'c00100': 320000.,
                  'auto_loan_interest': 12000.},
                 (0., 0., 0., 0.), id='car loan phased out'),
])
def test_MiscDed(call_calcfunc, rvars, expected):
    """
    Tests the MiscDed function against 2025 Schedule 1-A logic
    """
    actual = call_calcfunc('MiscDed', **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# ItemDed
# ----------------------------------------------------------------------


# ItemDed test cases use the 2025 current-law values, which match the
# 2025 Schedule A:
#   line 3 medical floor is 7.5 percent of AGI;
#   line 5e SALT cap is 40000 reduced by 30 percent of AGI above 500000
#     (250000 when married filing separately), but not below 10000, with
#     half of that amount allowed when married filing separately;
#   line 14 charity is limited to 60 percent of AGI, with noncash gifts
#     limited to 30 percent of AGI;
#   line 15 casualty losses and line 16 other deductions are zero under
#     Tax-Calculator current law (ID_Casualty_hc and ID_Miscellaneous_hc
#     are both one).
# The Pease limitation (ID_ps, ID_prt, ID_crt), the top-bracket reduction
# (ID_reduction_rate), and the total cap (ID_c) have no 2025 Schedule A
# counterpart and are inert under 2025 current law.  The returned tuple
# is (c17000, c18300, c19200, c19700, c20500, c20800, c21040, c21060,
# c04470), which are Schedule A lines 4, 7, 10, 14, 15, and 16, the
# Pease reduction, line 17, and the itemized deduction.
ID_PEASE_REFORM = {
    'ID_ps': {2025: [300000., 300000., 300000., 300000., 300000.]},
    'ID_prt': {2025: 0.03},
    'ID_crt': {2025: 0.8},
}
ID_REDUCTION_REFORM = {'ID_reduction_rate': {2025: 0.05}}
ID_CAP_REFORM = {'ID_c': {2025: [25000., 25000., 25000., 25000., 25000.]}}
ID_MEDICAL_AGED_REFORM = {
    'ID_Medical_frt': {2025: 0.10},
    'ID_Medical_frt_add4aged': {2025: -0.025},
}
ID_ALL_ITEMS = {
    'MARS': 1, 'c00100': 100000., 'e17500': 10000., 'e18400': 8000.,
    'e18500': 7000., 'e19200': 12000., 'e19800': 10000., 'e20100': 5000.,
    'g20500': 5000., 'e20400': 5000.,
}


@pytest.mark.parametrize('reform, rvars, expected', [
    # line 4: 10000 - 0.075 * 100000
    pytest.param(None, {'MARS': 1, 'c00100': 100000., 'e17500': 10000.},
                 (2500., 0., 0., 0., 0., 0., 0., 2500., 2500.),
                 id='medical'),
    # line 4: expenses below the 7.5 percent floor
    pytest.param(None, {'MARS': 1, 'c00100': 100000., 'e17500': 5000.},
                 (0., 0., 0., 0., 0., 0., 0., 0., 0.),
                 id='medical below floor'),
    # line 4: negative AGI means a zero floor
    pytest.param(None, {'MARS': 1, 'c00100': -5000., 'e17500': 1000.},
                 (1000., 0., 0., 0., 0., 0., 0., 1000., 1000.),
                 id='medical negative AGI'),
    # pre-2017-style aged floor reform: line 4 = 10000 - 0.10 * 100000
    pytest.param(ID_MEDICAL_AGED_REFORM,
                 {'MARS': 1, 'c00100': 100000., 'e17500': 10000.},
                 (0., 0., 0., 0., 0., 0., 0., 0., 0.),
                 id='reform medical not aged'),
    # aged floor reform: line 4 = 10000 - (0.10 - 0.025) * 100000
    pytest.param(ID_MEDICAL_AGED_REFORM,
                 {'MARS': 1, 'age_head': 66, 'c00100': 100000.,
                  'e17500': 10000.},
                 (2500., 0., 0., 0., 0., 0., 0., 2500., 2500.),
                 id='reform medical aged head'),
    # aged floor reform: only the spouse is aged 65 or older
    pytest.param(ID_MEDICAL_AGED_REFORM,
                 {'MARS': 2, 'age_head': 60, 'age_spouse': 65,
                  'c00100': 100000., 'e17500': 10000.},
                 (2500., 0., 0., 0., 0., 0., 0., 2500., 2500.),
                 id='reform medical aged spouse'),
    # line 7: 8000 + 7000 is below the 40000 cap
    pytest.param(None, {'MARS': 1, 'c00100': 100000., 'e18400': 8000.,
                        'e18500': 7000.},
                 (0., 15000., 0., 0., 0., 0., 0., 15000., 15000.),
                 id='SALT below cap'),
    # line 7: min(30000 + 20000, 40000)
    pytest.param(None, {'MARS': 2, 'c00100': 200000., 'e18400': 30000.,
                        'e18500': 20000.},
                 (0., 40000., 0., 0., 0., 0., 0., 40000., 40000.),
                 id='SALT cap'),
    # line 7: min(30000, 20000) when married filing separately
    pytest.param(None, {'MARS': 3, 'c00100': 100000., 'e18400': 30000.},
                 (0., 20000., 0., 0., 0., 0., 0., 20000., 20000.),
                 id='SALT cap separate'),
    # line 7: min(50000, 40000 - 0.3 * (550000 - 500000))
    pytest.param(None, {'MARS': 1, 'c00100': 550000., 'e18400': 50000.},
                 (0., 25000., 0., 0., 0., 0., 0., 25000., 25000.),
                 id='SALT cap phase-out'),
    # line 7: min(50000, max(40000 - 0.3 * (700000 - 500000), 10000))
    pytest.param(None, {'MARS': 1, 'c00100': 700000., 'e18400': 50000.},
                 (0., 10000., 0., 0., 0., 0., 0., 10000., 10000.),
                 id='SALT cap floor'),
    # line 7: min(50000, (40000 - 0.3 * (275000 - 250000)) / 2)
    pytest.param(None, {'MARS': 3, 'c00100': 275000., 'e18400': 50000.},
                 (0., 16250., 0., 0., 0., 0., 0., 16250., 16250.),
                 id='SALT cap phase-out separate'),
    # line 7: min(50000, max(40000 - 0.3 * (350000 - 250000), 10000) / 2)
    pytest.param(None, {'MARS': 3, 'c00100': 350000., 'e18400': 50000.},
                 (0., 5000., 0., 0., 0., 0., 0., 5000., 5000.),
                 id='SALT cap floor separate'),
    # issue 3209: line 7: min(25000, max(40000 - 0.3 * (300000 - 250000),
    # 10000) / 2) when married filing separately
    pytest.param(None, {'MARS': 3, 'c00100': 300000., 'e18400': 25000.,
                        'e19200': 20000.},
                 (0., 12500., 20000., 0., 0., 0., 0., 32500., 32500.),
                 id='SALT cap phase-out separate issue 3209'),
    # line 10: interest is not limited
    pytest.param(None, {'MARS': 1, 'c00100': 100000., 'e19200': 12000.},
                 (0., 0., 12000., 0., 0., 0., 0., 12000., 12000.),
                 id='interest'),
    # line 14: 10000 + 5000 is below the AGI limits
    pytest.param(None, {'MARS': 1, 'c00100': 100000., 'e19800': 10000.,
                        'e20100': 5000.},
                 (0., 0., 0., 15000., 0., 0., 0., 15000., 15000.),
                 id='charity'),
    # line 14: noncash gifts limited to 0.3 * 100000
    pytest.param(None, {'MARS': 1, 'c00100': 100000., 'e20100': 40000.},
                 (0., 0., 0., 30000., 0., 0., 0., 30000., 30000.),
                 id='charity noncash limit'),
    # line 14: total gifts limited to 0.6 * 100000
    pytest.param(None, {'MARS': 1, 'c00100': 100000., 'e19800': 80000.},
                 (0., 0., 0., 60000., 0., 0., 0., 60000., 60000.),
                 id='charity total limit'),
    # line 14: 20000 + min(0.3 * 100000, 40000) = 50000 is below
    # 0.6 * 100000
    pytest.param(None, {'MARS': 1, 'c00100': 100000., 'e19800': 20000.,
                        'e20100': 40000.},
                 (0., 0., 0., 50000., 0., 0., 0., 50000., 50000.),
                 id='charity cash and noncash limit'),
    # line 17: 2500 + 15000 + 12000 + 15000 + 0 + 0
    pytest.param(None, ID_ALL_ITEMS,
                 (2500., 15000., 12000., 15000., 0., 0., 0., 44500.,
                  44500.),
                 id='all items'),
    # Pease reform: line 17 = 2500 + 15000 + 12000 + 15000 = 44500;
    # AGI below the 300000 Pease threshold, so no reduction
    pytest.param(ID_PEASE_REFORM, ID_ALL_ITEMS,
                 (2500., 15000., 12000., 15000., 0., 0., 0., 44500.,
                  44500.),
                 id='Pease reform below threshold'),
    # Pease reform: line 4 = 40000 - 0.075 * 400000 = 10000;
    # line 17 = 10000 + 20000 + 10000 = 40000;
    # reduction = min(0.8 * (40000 - 10000), 0.03 * (400000 - 300000))
    pytest.param(ID_PEASE_REFORM, {'MARS': 1, 'c00100': 400000.,
                                   'e17500': 40000., 'e18400': 20000.,
                                   'e19200': 10000.},
                 (10000., 20000., 10000., 0., 0., 0., 3000., 40000.,
                  37000.),
                 id='Pease reform'),
    # reduction reform: the reduction is applied in ItemDedReduction and
    # not in ItemDed, even when taxable income is above the threshold
    pytest.param(ID_REDUCTION_REFORM, {'MARS': 1, 'c00100': 700000.,
                                       'e19200': 20000.},
                 (0., 0., 20000., 0., 0., 0., 0., 20000., 20000.),
                 id='reduction reform'),
    # reduction reform: taxable income below the top bracket threshold
    pytest.param(ID_REDUCTION_REFORM, {'MARS': 1, 'c00100': 600000.,
                                       'e19200': 20000.},
                 (0., 0., 20000., 0., 0., 0., 0., 20000., 20000.),
                 id='reduction reform below threshold'),
    # cap reform: min(44500, 25000)
    pytest.param(ID_CAP_REFORM, ID_ALL_ITEMS,
                 (2500., 15000., 12000., 15000., 0., 0., 0., 44500.,
                  25000.),
                 id='cap reform'),
])
def test_ItemDed(call_calcfunc, reform, rvars, expected):
    """
    Tests the ItemDed function against 2025 Schedule A logic
    """
    actual = call_calcfunc('ItemDed', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# AdditionalMedicareTax
# ----------------------------------------------------------------------


# AdditionalMedicareTax test cases use the 2025 current-law values,
# which match 2025 Form 8959: a 0.009 rate (line 7 and line 13) and a
# threshold (line 5 and line 9) of 200000 (250000 when married filing
# jointly and 125000 when married filing separately).  A qualifying
# surviving spouse (MARS 5) uses the 200000 threshold on Form 8959 but
# the 250000 threshold on Form 8960.  Sch SE line 4a keeps 0.9235 of
# self-employment earnings.


@pytest.mark.parametrize('rvars, expected', [
    # Part I: 0.009 * (300000 - 200000)
    pytest.param({'MARS': 1, 'e00200': 300000.}, 900., id='single'),
    # Part I: 0.009 * (300000 - 250000)
    pytest.param({'MARS': 2, 'e00200': 300000.}, 450., id='joint'),
    # Part I: 0.009 * (300000 - 125000)
    pytest.param({'MARS': 3, 'e00200': 300000.}, 1575., id='separate'),
    # Part I: 0.009 * (300000 - 200000)
    pytest.param({'MARS': 4, 'e00200': 300000.}, 900.,
                 id='head of household'),
    # Part I: 0.009 * (300000 - 200000)
    pytest.param({'MARS': 5, 'e00200': 300000.}, 900.,
                 id='surviving spouse'),
    # Part I: wages at the threshold produce no tax
    pytest.param({'MARS': 1, 'e00200': 200000.}, 0.,
                 id='wages at threshold'),
    # Part II: line 8 = 0.9235 * 100000 = 92350;
    # line 11 = 200000 - 150000 = 50000; line 13 = 0.009 * 42350
    pytest.param({'MARS': 1, 'e00200': 150000., 'e00900p': 100000.},
                 381.15, id='SE uses remaining threshold'),
    # line 18 adds Part I and Part II: line 7 = 0.009 * 100000 = 900;
    # line 11 = 0, so line 13 = 0.009 * 92350 = 831.15
    pytest.param({'MARS': 1, 'e00200': 300000., 'e00900p': 100000.},
                 1731.15, id='both parts'),
    # every per-spouse component of Sch SE line 6 reaches line 8:
    # line 8 = 0.9235 * (60000 + 6000) = 60951; wages equal the joint
    # threshold, so line 11 = 0 and line 13 = 0.009 * 60951
    pytest.param({'MARS': 2, 'e00200': 250000.,
                  'e00900p': 10000., 'e00900s': 1000.,
                  'e02100p': 20000., 'e02100s': 2000.,
                  'k1bx14p': 30000., 'k1bx14s': 3000.},
                 548.559, id='SE components'),
    # each spouse files a separate Sch SE, so the spouse loss does not
    # offset the taxpayer profit: line 8 = 0.9235 * 300000 = 277050;
    # line 13 = 0.009 * 277050 (flooring only the sum of the spouses
    # would give 0.009 * 0.9235 * 200000 = 1662.30)
    pytest.param({'MARS': 2, 'e00200': 250000.,
                  'e00900p': 300000., 'e00900s': -100000.},
                 2493.45, id='SE floors each spouse'),
    # line 1 Medicare wages (W-2 box 5) include the pension
    # contributions that e00200 (W-2 box 1) excludes:
    # line 1 = 230000 + 15000 + 10000 = 255000;
    # line 7 = 0.009 * (255000 - 250000)
    pytest.param({'MARS': 2, 'e00200': 230000.,
                  'pencon_p': 15000., 'pencon_s': 10000.},
                 45., id='pension contributions'),
    # a spouse whose Sch SE line 4c amount is below $400 has no SE
    # income on line 8: line 8 = 0.9235 * 10000 = 9235 (the spouse's
    # 277.05 is excluded); line 11 = 0, so line 13 = 0.009 * 9235
    pytest.param({'MARS': 2, 'e00200': 250000.,
                  'e00900p': 10000., 'e00900s': 300.},
                 83.115, id='SE floor per spouse'),
])
def test_AdditionalMedicareTax(call_calcfunc, rvars, expected):
    """
    Tests the AdditionalMedicareTax function against 2025 Form 8959
    logic: Part I (lines 1-7) taxes Medicare wages above the threshold,
    Part II (lines 8-13) taxes self-employment income above what remains
    of the threshold, and line 18 adds the two parts
    """
    actual = call_calcfunc('AdditionalMedicareTax', **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# StdDed
# ----------------------------------------------------------------------


# StdDed test cases use 2025 current-law policy values, which match the
# 2025 Form 1040 line 12 standard deduction chart:
#   STD = [15750, 31500, 15750, 23625, 31500] by MARS, and
#   STD_Aged = [2000, 1600, 1600, 2000, 1600] by MARS per 65+/blind box,
# and the 2025 Standard Deduction Worksheet for Dependents:
#   STD_Dep_earned_add = 450 (line 2) and STD_Dep = 1350 (line 4).
# The 2025 nonitemizer charitable deduction ceiling is zero.


@pytest.mark.stded
@pytest.mark.parametrize('rvars, expected', [
    # line 12 chart: single, under 65 and not blind
    pytest.param({'MARS': 1, 'age_head': 45}, 15750., id='single'),
    # line 12 chart: single, 65 or older: 15750 + 2000
    pytest.param({'MARS': 1, 'age_head': 66}, 17750., id='single aged'),
    # line 12 chart: single, 65 or older and blind: 15750 + 2 * 2000
    pytest.param({'MARS': 1, 'age_head': 66, 'blind_head': 1}, 19750.,
                 id='single aged blind'),
    # line 12 chart: married filing jointly, both under 65
    pytest.param({'MARS': 2, 'age_head': 45, 'age_spouse': 44}, 31500.,
                 id='joint'),
    # line 12 chart: married filing jointly, spouse 65 or older:
    # 31500 + 1600
    pytest.param({'MARS': 2, 'age_head': 44, 'age_spouse': 66}, 33100.,
                 id='joint spouse aged'),
    # line 12 chart: married filing jointly, both 65 or older and
    # spouse blind: 31500 + 3 * 1600
    pytest.param({'MARS': 2, 'age_head': 66, 'age_spouse': 67,
                  'blind_spouse': 1},
                 36300., id='joint both aged spouse blind'),
    # line 12 chart: married filing separately, 65 or older:
    # 15750 + 1600; spouse boxes count only on a joint return, so the
    # spouse age and blindness are ignored
    pytest.param({'MARS': 3, 'age_head': 66, 'age_spouse': 70,
                  'blind_spouse': 1},
                 17350., id='separate aged'),
    # line 12 instructions: married filing separately and spouse
    # itemizes, so the standard deduction is zero
    pytest.param({'MARS': 3, 'age_head': 66, 'MIDR': 1}, 0.,
                 id='separate spouse itemizes'),
    # line 12 chart: head of household, 65 or older: 23625 + 2000
    pytest.param({'MARS': 4, 'age_head': 66}, 25625., id='head aged'),
    # line 12 chart: qualifying surviving spouse, blind: 31500 + 1600
    pytest.param({'MARS': 5, 'age_head': 50, 'blind_head': 1}, 33100.,
                 id='surviving spouse blind'),
    # dependent worksheet: line 3 = 500 + 450 = 950;
    # line 5 = max(950, 1350) = 1350; result = min(1350, 15750)
    pytest.param({'MARS': 1, 'DSI': 1, 'age_head': 16, 'earned': 500.}, 1350.,
                 id='dependent low earnings'),
    # dependent worksheet: line 3 = 5000 + 450 = 5450;
    # line 5 = max(5450, 1350) = 5450; result = min(5450, 15750)
    pytest.param({'MARS': 1, 'DSI': 1, 'age_head': 20, 'earned': 5000.}, 5450.,
                 id='dependent middle earnings'),
    # dependent worksheet: line 3 = 20000 + 450 = 20450;
    # line 5 = max(20450, 1350) = 20450; result = min(20450, 15750)
    pytest.param({'MARS': 1, 'DSI': 1, 'age_head': 20, 'earned': 20000.},
                 15750., id='dependent high earnings'),
    # dependent worksheet: min(5450, 15750) as above plus one 65+/blind
    # box amount for a blind single dependent: 5450 + 2000
    pytest.param({'MARS': 1, 'DSI': 1, 'age_head': 20, 'earned': 5000.,
                  'blind_head': 1}, 7450., id='dependent blind'),
    # cash charitable contributions do not raise the standard deduction
    # because the 2025 nonitemizer charitable deduction ceiling is zero
    pytest.param({'MARS': 1, 'age_head': 45, 'e19800': 1000.}, 15750.,
                 id='single with charity'),
])
def test_StdDed(call_calcfunc, rvars, expected):
    """
    Tests the StdDed function against 2025 Form 1040 line 12 logic
    """
    actual = call_calcfunc('StdDed', **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# TaxInc
# ----------------------------------------------------------------------


# TaxInc test cases use the 2025 current-law QBI deduction parameters,
# which match 2025 Form 8995 and Form 8995-A: a 20 percent deduction
# rate, a taxable income threshold of 197300 (394600 when married filing
# jointly), and a phase-in range of 50000 (100000 when married filing
# jointly).  The minimum QBI deduction does not begin until 2026.
# The returned tuple is (c04800, qbided).
QBID_MIN_REFORM = {
    'PT_qbid_min_ded': {2025: 400},
    'PT_qbid_min_qbi': {2025: 1000},
}
QBID_PHASEOUT_REFORM = {
    'PT_qbid_ps': {2025: [40000, 80000, 40000, 40000, 80000]},
    'PT_qbid_prt': {2025: 0.1},
}
QBID_UNLIMITED_REFORM = {'PT_qbid_limited': {2025: False}}


@pytest.mark.parametrize('reform, rvars, expected', [
    # Form 1040 line 15: 80000 - 15750 with no QBI
    pytest.param(None,
                 {'MARS': 1, 'c00100': 80000., 'standard': 15750.},
                 (64250., 0.), id='no QBI'),
    # Form 1040 line 12 is the larger of itemized and standard
    # deductions: 100000 - 25000
    pytest.param(None,
                 {'MARS': 1, 'c00100': 100000., 'standard': 15750.,
                  'c04470': 25000.},
                 (75000., 0.), id='itemizer'),
    # Sch 1-A deductions (Form 1040 line 13b) are subtracted:
    # 80000 - 17750 - (6000 + 5000 + 3000 + 1000)
    pytest.param(None,
                 {'MARS': 1, 'c00100': 80000., 'standard': 17750.,
                  'senior_deduction': 6000., 'tip_income_deduction': 5000.,
                  'overtime_income_deduction': 3000.,
                  'auto_loan_interest_deduction': 1000.},
                 (47250., 0.), id='Sch 1-A deductions'),
    # Form 8995: QBI = 100000 - 7000 (deductible SE tax) = 93000;
    # line 5 = 0.2 * 93000 = 18600; line 11 = 200000 - 31500 = 168500;
    # line 14 = 0.2 * 168500 = 33700; line 15 = 18600
    pytest.param(None,
                 {'MARS': 2, 'c00100': 200000., 'standard': 31500.,
                  'e00900': 100000., 'c03260': 7000.},
                 (149900., 18600.), id='Form 8995'),
    # Form 8995: line 5 = 0.2 * 50000 = 10000; line 11 = 44250;
    # line 12 = 10000 qualified dividends; line 14 = 0.2 * 34250 = 6850
    pytest.param(None,
                 {'MARS': 1, 'c00100': 60000., 'standard': 15750.,
                  'e26270': 50000., 'e00650': 10000.},
                 (37400., 6850.), id='Form 8995 income limit'),
    # Form 8995: line 12 net capital gain = 10000 LTCG - 4000 STCL;
    # line 14 = 0.2 * (44250 - 6000) = 7650
    pytest.param(None,
                 {'MARS': 1, 'c00100': 60000., 'standard': 15750.,
                  'e26270': 50000., 'p22250': -4000., 'p23250': 10000.},
                 (36600., 7650.), id='Form 8995 net capital gain'),
    # Form 8995: line 12 net capital gain includes capital gain
    # distributions reported directly on Form 1040 line 7 (e01100);
    # line 14 = 0.2 * (44250 - 6000) = 7650 (compare the case above)
    pytest.param(None,
                 {'MARS': 1, 'c00100': 60000., 'standard': 15750.,
                  'e26270': 50000., 'e01100': 6000.},
                 (36600., 7650.), id='Form 8995 capital gain distributions'),
    # Form 8995-A above the 247300 phase-in end: line 3 = 60000;
    # line 5 = 0.5 * 80000 = 40000; line 9 = 0.25 * 80000 = 20000;
    # line 11 = min(60000, 40000); line 36 = 0.2 * 384250 = 76850
    pytest.param(None,
                 {'MARS': 1, 'c00100': 400000., 'standard': 15750.,
                  'e26270': 300000., 'PT_binc_w2_wages': 80000.},
                 (344250., 40000.), id='Form 8995-A wage limit'),
    # Form 8995-A: line 5 = 0.5 * 20000 = 10000;
    # line 9 = 0.25 * 20000 + 0.025 * 1000000 = 30000;
    # line 11 = min(60000, 30000)
    pytest.param(None,
                 {'MARS': 1, 'c00100': 400000., 'standard': 15750.,
                  'e26270': 300000., 'PT_binc_w2_wages': 20000.,
                  'PT_ubia_property': 1e6},
                 (354250., 30000.), id='Form 8995-A UBIA limit'),
    # Form 8995-A: an SSTB above the phase-in end gets no deduction
    pytest.param(None,
                 {'MARS': 1, 'c00100': 400000., 'standard': 15750.,
                  'e26270': 300000., 'PT_binc_w2_wages': 80000.,
                  'PT_SSTB_income': 1},
                 (384250., 0.), id='Form 8995-A SSTB above phase-in'),
    # Form 8995-A Part III: taxable income 222000; line 24 =
    # (222000 - 197300) / 50000 = 0.494; line 3 = 20000; line 10 =
    # 0.5 * 10000 = 5000; line 25 = 0.494 * (20000 - 5000) = 7410;
    # line 26 = 20000 - 7410 = 12590
    pytest.param(None,
                 {'MARS': 1, 'c00100': 237750., 'standard': 15750.,
                  'e26270': 100000., 'PT_binc_w2_wages': 10000.},
                 (209410., 12590.), id='Form 8995-A phase-in'),
    # Form 8995-A Schedule A: applicable percentage =
    # (247300 - 222000) / 50000 = 0.506; line 3 = 0.506 * 20000 = 10120;
    # line 10 = 0.506 * 5000 = 2530; line 25 = 0.494 * (10120 - 2530) =
    # 3749.46; line 26 = 10120 - 3749.46 = 6370.54
    pytest.param(None,
                 {'MARS': 1, 'c00100': 237750., 'standard': 15750.,
                  'e26270': 100000., 'PT_binc_w2_wages': 10000.,
                  'PT_SSTB_income': 1},
                 (215629.46, 6370.54), id='Form 8995-A SSTB phase-in'),
    # Form 8995-A Part III with joint filers: taxable income 419600;
    # line 24 = (419600 - 394600) / 100000 = 0.25; line 3 = 40000;
    # line 10 = 0.5 * 20000 = 10000; line 25 = 0.25 * 30000 = 7500;
    # line 26 = 40000 - 7500 = 32500
    pytest.param(None,
                 {'MARS': 2, 'c00100': 451100., 'standard': 31500.,
                  'e26270': 200000., 'PT_binc_w2_wages': 20000.},
                 (387100., 32500.), id='Form 8995-A joint phase-in'),
    # reform-only minimum deduction: QBI 1500 at least 1000, so the
    # deduction rises from 0.2 * 1500 = 300 to 400
    pytest.param(QBID_MIN_REFORM,
                 {'MARS': 1, 'c00100': 50000., 'standard': 15750.,
                  'e00900': 1500.},
                 (33850., 400.), id='reform minimum deduction'),
    # reform-only minimum deduction: QBI 900 below 1000, so no minimum
    pytest.param(QBID_MIN_REFORM,
                 {'MARS': 1, 'c00100': 50000., 'standard': 15750.,
                  'e00900': 900.},
                 (34070., 180.), id='reform QBI below minimum'),
    # reform-only phase-out: line 15 = min(10000, 0.2 * 44250) = 8850
    # (see the Form 8995 income limit case without dividends);
    # 8850 - 0.1 * (44250 - 40000) = 8425; 44250 - 8425
    pytest.param(QBID_PHASEOUT_REFORM,
                 {'MARS': 1, 'c00100': 60000., 'standard': 15750.,
                  'e26270': 50000.},
                 (35825., 8425.), id='reform QBID phase-out'),
    # reform with no TCJA limits: the deduction is 0.2 * 300000 despite
    # zero W-2 wages (see the Form 8995-A wage limit case)
    pytest.param(QBID_UNLIMITED_REFORM,
                 {'MARS': 1, 'c00100': 400000., 'standard': 15750.,
                  'e26270': 300000.},
                 (324250., 60000.), id='reform QBID unlimited'),
])
def test_TaxInc(call_calcfunc, reform, rvars, expected):
    """
    Tests the TaxInc function against 2025 Form 1040 line 15 logic and
    2025 Form 8995 and Form 8995-A logic
    """
    actual = call_calcfunc('TaxInc', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# ItemDedReduction
# ----------------------------------------------------------------------


# ItemDedReduction test cases use the 2026 current-law values: a
# reduction rate of 0.05405405 (about 2/37) and a start of the 37 percent
# bracket of 640600 (768700 when married filing jointly).  The returned
# tuple is (c21040, c04470, c04800).


@pytest.mark.parametrize('year, rvars, expected', [
    # income before itemized deductions is below the start of the bracket
    pytest.param(2026, {'MARS': 1, 'c00100': 640000., 'c04470': 50000.,
                        'c04800': 590000.},
                 (0., 50000., 590000.), id='below threshold'),
    # excess of 900000 - 640600 is more than itemized deductions:
    # 0.05405405 * 100000 = 5405.405
    pytest.param(2026, {'MARS': 1, 'c00100': 900000., 'c04470': 100000.,
                        'c04800': 800000.},
                 (5405.405, 94594.595, 805405.405),
                 id='limited by deductions'),
    # excess is net of the QBI deduction: 700000 - 400 - 640600 = 59000;
    # 0.05405405 * 59000 = 3189.18895
    pytest.param(2026, {'MARS': 1, 'c00100': 700000., 'c04470': 100000.,
                        'qbided': 400., 'c04800': 599600.},
                 (3189.18895, 96810.81105, 602789.18895),
                 id='limited by income'),
    # excess is net of Sch 1-A deductions:
    # 800000 - (1000 + 2000 + 3000 + 4000) - 768700 = 21300;
    # 0.05405405 * 21300 = 1151.351265
    pytest.param(2026, {'MARS': 2, 'c00100': 800000., 'c04470': 100000.,
                        'senior_deduction': 1000.,
                        'tip_income_deduction': 2000.,
                        'overtime_income_deduction': 3000.,
                        'auto_loan_interest_deduction': 4000.,
                        'c04800': 690000.},
                 (1151.351265, 98848.648735, 691151.351265),
                 id='Sch 1-A deductions'),
    # nonitemizer has nothing to reduce
    pytest.param(2026, {'MARS': 1, 'c00100': 900000., 'c04800': 883900.},
                 (0., 0., 883900.), id='nonitemizer'),
    # no reduction before 2026
    pytest.param(2025, {'MARS': 1, 'c00100': 900000., 'c04470': 100000.,
                        'c04800': 800000.},
                 (0., 100000., 800000.), id='before 2026'),
])
def test_ItemDedReduction(call_calcfunc, year, rvars, expected):
    """
    Tests the ItemDedReduction function against IRC 68 as amended by OBBBA
    """
    actual = call_calcfunc('ItemDedReduction', year=year, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


def test_section_68_reduction_in_calculator():
    """
    Tests that the 2026 section 68 reduction is net of the QBI deduction,
    is applied only once, and is undone in computing AMT income.  The
    amounts are those in the 'limited by income' case above.
    """
    pol = Policy()
    pol.set_year(2026)
    idata = {
        'RECID': [1], 'MARS': [1], 'e00200': [698000.], 'e00200p': [698000.],
        'e02000': [2000.], 'e26270': [2000.], 'e19200': [100000.],
    }
    recs = Records(data=pd.DataFrame(idata), start_year=2026,
                   gfactors=None, weights=None)
    calc = Calculator(policy=pol, records=recs, sync_years=False)
    calc.calc_all()
    expected = {
        'c00100': 700000.,
        'qbided': 400.,
        'c21060': 100000.,
        'c21040': 3189.18895,
        'c04470': 96810.81105,
        'c04800': 602789.18895,  # 700000 - 400 - 96810.81105
        'c62100': 599600.,  # 700000 - 400 - 100000
    }
    for name, value in expected.items():
        actual = calc.array(name)[0]
        assert np.allclose(actual, value), f'{name}: {actual} != {value}'


def test_section_68_reduction_and_QBID():
    """
    Tests that Calculator applies the section 68 reduction after
    determining a QBI deduction that ignores the reduction (IRC section
    199A(e)(1)), and applies the reduction only once.  (Test from PR 3236.)

    A joint couple in 2026 has 100000 of wages, 900000 of S corporation
    income (with W-2 wages of 900000), 40000 of mortgage interest, and
    65000 of cash gifts, of which 0.005 * 1000000 is not deductible.
    Form 8995-A: line 33 = 1000000 - 100000 = 900000; line 36 = 0.2 *
    900000 = 180000, which equals line 32.  Section 68: income excess =
    1000000 - 180000 - 768700 = 51300; reduction = 0.05405405 * 51300 =
    2772.97.  A second couple is the same except all income is from the S
    corporation: line 36 = 180000 is less than line 32 = 200000.
    """
    data = pd.DataFrame({
        'RECID': [1, 2],
        'MARS': [2, 2],
        'XTOT': [2, 2],
        'e00200': [100000., 0.],
        'e00200p': [100000., 0.],
        'e02000': [900000., 1000000.],
        'e26270': [900000., 1000000.],
        'PT_binc_w2_wages': [900000., 900000.],
        'e19200': [40000., 40000.],
        'e19800': [65000., 65000.],
    })
    recs = Records(data=data, start_year=2026, gfactors=None, weights=None,
                   adjust_ratios=None)
    calc = Calculator(policy=Policy(), records=recs)
    calc.calc_all()
    assert np.allclose(calc.array('qbided'), 180000.)
    assert np.allclose(calc.array('c21040'), 2772.97)
    assert np.allclose(calc.array('c04470'), 97227.03)
    assert np.allclose(calc.array('c04800'), 722772.97)


# ----------------------------------------------------------------------
# SchXYZ
# ----------------------------------------------------------------------


# SchXYZ test cases use the 2025 current-law rates and brackets, which
# match the 2025 Tax Rate Schedules X, Y-1, Y-2, and Z.
TOP_BRACKET_REFORM = {
    'II_brk7': {2025: [20e6, 20e6, 20e6, 20e6, 20e6]},
    'II_rt8': {2025: 0.44},
}


@pytest.mark.parametrize('reform, rvars, expected', [
    # Schedule X: 0.10 * 10000
    pytest.param(None, {'MARS': 1, 'taxable_income': 10000.}, 1000.,
                 id='single 10 percent bracket'),
    # Schedule X: 1192.50 + 0.12 * (30000 - 11925)
    pytest.param(None, {'MARS': 1, 'taxable_income': 30000.}, 3361.5,
                 id='single 12 percent bracket'),
    # Schedule X: 1192.50 + 0.12 * (48475 - 11925)
    #             + 0.22 * (50000 - 48475)
    pytest.param(None, {'MARS': 1, 'taxable_income': 50000.}, 5914.,
                 id='single'),
    # Schedule X: 17651 + 0.24 * (150000 - 103350)
    pytest.param(None, {'MARS': 1, 'taxable_income': 150000.}, 28847.,
                 id='single 24 percent bracket'),
    # Schedule X: 40199 + 0.32 * (225000 - 197300)
    pytest.param(None, {'MARS': 1, 'taxable_income': 225000.}, 49063.,
                 id='single 32 percent bracket'),
    # Schedule X: 57231 + 0.35 * (400000 - 250525)
    pytest.param(None, {'MARS': 1, 'taxable_income': 400000.},
                 109547.25, id='single 35 percent bracket'),
    # Schedule X: 188769.75 + 0.37 * (1000000 - 626350)
    pytest.param(None, {'MARS': 1, 'taxable_income': 1e6}, 327020.25,
                 id='single top bracket'),
    # Schedule Y-1: 2385 + 0.12 * (96950 - 23850)
    #               + 0.22 * (100000 - 96950)
    pytest.param(None, {'MARS': 2, 'taxable_income': 100000.}, 11828.,
                 id='joint'),
    # Schedule Y-2: 101077.25 + 0.37 * (400000 - 375800)
    pytest.param(None, {'MARS': 3, 'taxable_income': 400000.},
                 110031.25, id='separate top bracket'),
    # Schedule Z: 1700 + 0.12 * (60000 - 17000)
    pytest.param(None, {'MARS': 4, 'taxable_income': 60000.}, 6860.,
                 id='head of household'),
    # Schedule Y-1 is used by a qualifying surviving spouse:
    # 2385 + 0.12 * (50000 - 23850)
    pytest.param(None, {'MARS': 5, 'taxable_income': 50000.}, 5523.,
                 id='surviving spouse'),
    # no tax on zero or negative taxable income
    pytest.param(None, {'MARS': 1, 'taxable_income': -1000.}, 0.,
                 id='negative taxable income'),
    # reform with a 44 percent rate above 20 million:
    # 188769.75 + 0.37 * (20000000 - 626350)
    #           + 0.44 * (100000000 - 20000000)
    pytest.param(TOP_BRACKET_REFORM,
                 {'MARS': 1, 'taxable_income': 100e6}, 42557020.25,
                 id='reform new top bracket'),
])
def test_SchXYZ(call_calcfunc, reform, rvars, expected):
    """
    Tests the SchXYZ function against the 2025 Tax Rate Schedules
    """
    actual = call_calcfunc('SchXYZ', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# SchXYZTax
# ----------------------------------------------------------------------


# SchXYZTax routes regular taxable income (c04800, Form 1040 line 15)
# through the SchXYZ function, so its test cases use the 2025
# current-law rates and brackets, which match the 2025 Tax Rate
# Schedules X, Y-1, Y-2, and Z.  The returned value is c05200, the tax
# on all taxable income computed without the capital-gains preference.


@pytest.mark.parametrize('reform, rvars, expected', [
    # Schedule X: 1192.50 + 0.12 * (48475 - 11925)
    #             + 0.22 * (50000 - 48475)
    pytest.param(None, {'MARS': 1, 'c04800': 50000.}, 5914.,
                 id='single'),
    # Schedule Y-1: 2385 + 0.12 * (96950 - 23850)
    #               + 0.22 * (100000 - 96950)
    pytest.param(None, {'MARS': 2, 'c04800': 100000.}, 11828.,
                 id='joint'),
    # Schedule Y-2: 101077.25 + 0.37 * (400000 - 375800)
    pytest.param(None, {'MARS': 3, 'c04800': 400000.}, 110031.25,
                 id='separate top bracket'),
    # Schedule Z: 1700 + 0.12 * (60000 - 17000)
    pytest.param(None, {'MARS': 4, 'c04800': 60000.}, 6860.,
                 id='head of household'),
    # Schedule Y-1 is used by a qualifying surviving spouse:
    # 2385 + 0.12 * (50000 - 23850)
    pytest.param(None, {'MARS': 5, 'c04800': 50000.}, 5523.,
                 id='surviving spouse'),
    # no tax on zero taxable income, and any prior c05200 value is
    # overwritten
    pytest.param(None, {'MARS': 1, 'c04800': 0., 'c05200': 999.}, 0.,
                 id='zero taxable income'),
    # reform with a 44 percent rate above 20 million:
    # 188769.75 + 0.37 * (20000000 - 626350)
    #           + 0.44 * (100000000 - 20000000)
    pytest.param(TOP_BRACKET_REFORM, {'MARS': 1, 'c04800': 100e6},
                 42557020.25, id='reform new top bracket'),
])
def test_SchXYZTax(call_calcfunc, reform, rvars, expected):
    """
    Tests the SchXYZTax function against the 2025 Tax Rate Schedules
    """
    actual = call_calcfunc('SchXYZTax', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# TopBracketBelow25
# ----------------------------------------------------------------------


# TopBracketBelow25 returns the amount of taxable income taxed at an
# ordinary rate below 25 percent, which is the 2025 Schedule D Tax
# Worksheet line 19 amount (the top of the 24% bracket) under 2025
# current law and the top of the 15% bracket under 2017 law.
II_RT4_REFORM = {'II_rt4': {2025: 0.25}}
II_RT2_REFORM = {'II_rt2': {2025: 0.25}}
II_RT1_REFORM = {'II_rt1': {2025: 0.25}}


@pytest.mark.parametrize('reform, year, MARS, expected', [
    # 2025 Sch D TW line 19 amount for single filers
    pytest.param(None, 2025, 1, 197300., id='single'),
    # 2025 Sch D TW line 19 amount for joint filers
    pytest.param(None, 2025, 2, 394600., id='joint'),
    # 2017 rates are 10/15/25/28/33/35/39.6, so the amount is the top
    # of the 15% bracket, which equals the 2017 0% capital-gain threshold
    pytest.param(None, 2017, 1, 37950., id='single 2017'),
    # reform raising the 24% rate to 25% makes the amount the top of
    # the 22% bracket
    pytest.param(II_RT4_REFORM, 2025, 1, 103350., id='reform 25 percent'),
    # reform raising the 12% rate to 25% makes the amount the top of
    # the 10% bracket
    pytest.param(II_RT2_REFORM, 2025, 1, 11925., id='reform rt2 25 percent'),
    # reform raising the 10% rate to 25% means no taxable income is
    # taxed below 25 percent
    pytest.param(II_RT1_REFORM, 2025, 1, 0., id='reform rt1 25 percent'),
])
def test_TopBracketBelow25(call_calcfunc, reform, year, MARS, expected):
    """
    Tests the TopBracketBelow25 function against the 2025 Schedule D Tax
    Worksheet line 19 amounts and the 2017 rate schedule
    """
    actual = call_calcfunc('TopBracketBelow25', reform=reform, year=year,
                           MARS=MARS)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# GainsTax
# ----------------------------------------------------------------------


# GainsTax test cases use the 2025 current-law values, which match the
# 2025 Qualified Dividends and Capital Gain Tax Worksheet (QDCGTW) and
# the 2025 Schedule D Tax Worksheet (Sch D TW): a 0% rate up to line 15
# amounts of 48350 (96700 when married filing jointly), a 15% rate up to
# line 26 amounts of 533400 (600050 when married filing jointly), and a
# 20% rate above that.  Sch D TW 25% and 28% rate gain is taxed at
# ordinary rates up to the line 19 amount of 197300 (394600 when married
# filing jointly), which is the top of the 24% bracket.  Each c05200
# value is the Tax Rate Schedule tax on c04800 (see test_SchXYZTax).
# The CG_rt4 and CG_brk3 parameters define a reform-only fourth rate
# bracket that is inert under 2025 current law; like the line 15 and
# line 26 amounts, CG_brk3 is a taxable-income threshold with gains
# stacked on top of ordinary income.  The returned tuple is
# (dwks10, dwks13, dwks14, dwks21, dwks45, c05700, taxbc).
CG_NODIFF_REFORM = {'CG_nodiff': {2025: True}}
CG_BRK3_REFORM = {
    'CG_brk3': {2025: [1e6, 1e6, 1e6, 1e6, 1e6]},
    'CG_rt4': {2025: 0.25},
}


@pytest.mark.parametrize('reform, rvars, expected', [
    # no qualified dividends or capital gains: taxbc = c05200
    pytest.param(None, {'MARS': 1, 'c04800': 50000., 'c05200': 5914.},
                 (0., 0., 0., 0., 0., 0., 5914.), id='no gains'),
    # QDCGTW: line 4 = 10000; line 5 = 50000 - 10000 = 40000;
    # line 9 = 48350 - 40000 = 8350 @ 0%; line 17 = 10000 - 8350
    # = 1650 @ 15%; line 22 = 1192.50 + 0.12 * (40000 - 11925);
    # line 23 = 0.15 * 1650 + 4561.50
    pytest.param(None,
                 {'MARS': 1, 'c04800': 50000., 'c05200': 5914.,
                  'e00650': 10000.},
                 (10000., 10000., 40000., 40000., 4809., 0., 4809.),
                 id='qualified dividends'),
    # Form 4952 line 4g election of 4000 reduces qualified dividends to
    # 6000: line 9 = 48350 - 44000 = 4350 @ 0%; 1650 @ 15%;
    # 1192.50 + 0.12 * (44000 - 11925) + 0.15 * 1650
    pytest.param(None,
                 {'MARS': 1, 'c04800': 50000., 'c05200': 5914.,
                  'e00650': 10000., 'e58990': 4000.},
                 (6000., 6000., 44000., 44000., 5289., 0., 5289.),
                 id='investment interest election'),
    # QDCGTW with capital gain distributions (no Sch D) for joint filers:
    # line 9 = 96700 - 80000 = 16700 @ 0%; 3300 @ 15%;
    # 2385 + 0.12 * (80000 - 23850) + 0.15 * 3300
    pytest.param(None,
                 {'MARS': 2, 'c04800': 100000., 'c05200': 11828.,
                  'e01100': 20000.},
                 (20000., 20000., 80000., 80000., 9618., 0., 9618.),
                 id='joint cap gain distributions'),
    # short-term gain only: no preferential-rate income, so the
    # worksheet tax equals the Tax Rate Schedule tax
    pytest.param(None,
                 {'MARS': 1, 'c04800': 50000., 'c05200': 5914.,
                  'c23650': 10000.},
                 (0., 0., 50000., 50000., 5914., 0., 5914.),
                 id='short-term gain only'),
    # long-term gain of 200000 all taxed @ 20%:
    # 188769.75 + 0.37 * (800000 - 626350) + 0.20 * 200000
    pytest.param(None,
                 {'MARS': 1, 'c04800': 1e6, 'c05200': 327020.25,
                  'p23250': 200000., 'c23650': 200000.},
                 (200000., 200000., 800000., 800000., 293020.25, 0.,
                  293020.25),
                 id='long-term gain top rate'),
    # Sch D TW with 30000 of un-recaptured section 1250 gain:
    # line 13 = 100000 - 30000; line 18 = 300000 - 100000;
    # line 21 = max(200000, min(230000, 197300)) = 200000;
    # 70000 @ 15% + 30000 @ 25% + Schedule X tax on 200000 of 41063
    pytest.param(None,
                 {'MARS': 1, 'c04800': 300000., 'c05200': 74547.25,
                  'p23250': 100000., 'c23650': 100000.,
                  'e24515': 30000.},
                 (100000., 70000., 230000., 200000., 59063., 0., 59063.),
                 id='section 1250 gain'),
    # Sch D TW with 30000 of 28% rate gain:
    # 70000 @ 15% + 30000 @ 28% + Schedule X tax on 200000 of 41063
    pytest.param(None,
                 {'MARS': 1, 'c04800': 300000., 'c05200': 74547.25,
                  'p23250': 100000., 'c23650': 100000.,
                  'e24518': 30000.},
                 (100000., 70000., 230000., 200000., 59963., 0., 59963.),
                 id='28 percent rate gain'),
    # Sch D TW with 30000 of un-recaptured section 1250 gain that is
    # below the line 19 amount: line 13 = 80000 - 30000; line 14 =
    # 140000 - 50000; line 18 = 140000 - 80000; line 19 = 140000;
    # line 21 = max(60000, min(90000, 140000)) = 90000, so the gain is
    # taxed at ordinary rates: 50000 @ 15% + Schedule X tax on 90000 of
    # 5578.50 + 0.22 * (90000 - 48475); line 46 = 17651 + 0.24 *
    # (140000 - 103350)
    pytest.param(None,
                 {'MARS': 1, 'c04800': 140000., 'c05200': 26447.,
                  'p23250': 80000., 'c23650': 80000.,
                  'e24515': 30000.},
                 (80000., 50000., 90000., 90000., 22214., 0., 22214.),
                 id='section 1250 gain below line 19'),
    # Sch D TW with 30000 of 28% rate gain that is below the line 19
    # amount: same worksheet amounts as the previous case
    pytest.param(None,
                 {'MARS': 1, 'c04800': 140000., 'c05200': 26447.,
                  'p23250': 80000., 'c23650': 80000.,
                  'e24518': 30000.},
                 (80000., 50000., 90000., 90000., 22214., 0., 22214.),
                 id='28 percent rate gain below line 19'),
    # reform-only CG_nodiff taxes qualified dividends at ordinary rates
    pytest.param(CG_NODIFF_REFORM,
                 {'MARS': 1, 'c04800': 50000., 'c05200': 5914.,
                  'e00650': 10000.},
                 (0., 0., 0., 0., 0., 0., 5914.), id='reform nodiff'),
    # reform-only fourth bracket taxes long-term gain stacked above
    # 1000000 of taxable income at 25%: the 1200000 gain occupies
    # taxable income from 800000 to 2000000, so 1000000 is above the
    # threshold: 188769.75 + 0.37 * (800000 - 626350) + 0.20 * 1200000
    #            + (0.25 - 0.20) * (2000000 - 1000000)
    pytest.param(CG_BRK3_REFORM,
                 {'MARS': 1, 'c04800': 2e6, 'c05200': 697020.25,
                  'p23250': 1.2e6, 'c23650': 1.2e6},
                 (1.2e6, 1.2e6, 800000., 800000., 543020.25, 0.,
                  543020.25),
                 id='reform fourth bracket'),
    # reform-only fourth bracket with ordinary income of 1500000 above
    # the 1000000 threshold, so all 200000 of long-term gain is taxed at
    # 25%: 188769.75 + 0.37 * (1500000 - 626350) + 0.25 * 200000
    pytest.param(CG_BRK3_REFORM,
                 {'MARS': 1, 'c04800': 1.7e6, 'c05200': 586020.25,
                  'p23250': 200000., 'c23650': 200000.},
                 (200000., 200000., 1.5e6, 1.5e6, 562020.25, 0.,
                  562020.25),
                 id='reform fourth bracket all gain'),
])
def test_GainsTax(call_calcfunc, reform, rvars, expected):
    """
    Tests the GainsTax function against the 2025 Qualified Dividends and
    Capital Gain Tax Worksheet and the 2025 Schedule D Tax Worksheet
    """
    actual = call_calcfunc('GainsTax', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


@pytest.mark.parametrize('rvars, expected', [
    # 2017 single filer with 30000 of un-recaptured section 1250 gain:
    # line 13 = 80000 - 30000; line 14 = 160000 - 50000; line 15 =
    # 37950; line 18 = 160000 - 80000; line 19 = 37950 (top of the 15%
    # bracket); line 21 = max(80000, min(110000, 37950)) = 80000;
    # 50000 @ 15% + 30000 @ 25% + Schedule X tax on 80000 of
    # 5226.25 + 0.25 * (80000 - 37950); line 46 = 18713.75 + 0.28 *
    # (160000 - 91900)
    pytest.param({'MARS': 1, 'c04800': 160000., 'c05200': 37781.75,
                  'p23250': 80000., 'c23650': 80000., 'e24515': 30000.},
                 (80000., 50000., 110000., 80000., 30738.75, 0.,
                  30738.75),
                 id='section 1250 gain'),
    # 2017 single filer with 30000 of 28% rate gain: same worksheet
    # amounts as the previous case, but 30000 @ 28% instead of 25%
    pytest.param({'MARS': 1, 'c04800': 160000., 'c05200': 37781.75,
                  'p23250': 80000., 'c23650': 80000., 'e24518': 30000.},
                 (80000., 50000., 110000., 80000., 31638.75, 0.,
                  31638.75),
                 id='28 percent rate gain'),
])
def test_GainsTax_2017(call_calcfunc, rvars, expected):
    """
    Tests that under 2017 law, whose 25% rate bracket starts at the top
    of the 15% bracket, the GainsTax function taxes 25% and 28% rate
    gain at ordinary rates only up to the top of the 15% bracket
    """
    actual = call_calcfunc('GainsTax', year=2017, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# AMT
# ----------------------------------------------------------------------


# AMT test cases use the 2025 current-law values, which match 2025 Form
# 6251: a line 5 exemption of 88100 (137000 when married filing jointly
# or a qualifying surviving spouse) that is reduced by 25% of AMTI above
# 626350 (1252700 when married filing jointly or a qualifying surviving
# spouse), a 26% rate up to a line 7 amount of 239100 and 28% above
# that, and Part III capital gains rates that match the 2025 QDCGTW and
# Sch D TW (see test_GainsTax).  The IRC 59(j) exemption for a filer
# under age 18 is limited to earned income plus 9550.  Each taxbc value
# is the regular tax on the implied taxable income (see test_SchXYZTax
# and test_GainsTax).  The pre-2017 AMT medical deduction add-back
# (AMT_Medical_frt) is inert under 2025 current law, as is the
# reform-only fourth Part III rate bracket defined by the AMT_CG_rt4 and
# AMT_CG_brk3 parameters, where, like the line 19 and line 25 amounts,
# AMT_CG_brk3 is a taxable-income threshold with gains stacked on top of
# ordinary income.  The returned tuple is (c62100, c09600, c05800),
# which are Form 6251 line 4, Form 6251 line 11, and Form 1040 line 16
# plus Sch 2 line 1.
AMT_MEDICAL_REFORM = {'AMT_Medical_frt': {2025: 0.025}}
AMT_SEPARATE_EM_REFORM = {
    'AMT_em': {2025: [88100, 137000, 100000, 88100, 137000]},
}
AMT_PRT_REFORM = {  # 2026 OBBBA exemption parameters in 2025
    'AMT_em': {2025: [90100, 140200, 70100, 90100, 140200]},
    'AMT_em_ps': {2025: [500000, 1000000, 500000, 500000, 1000000]},
    'AMT_prt': {2025: 0.5},
}
AMT_CHILD_EM_C_AGE_REFORM = {'AMT_child_em_c_age': {2025: 19}}
AMT_CG_BRK3_REFORM = {
    'AMT_CG_brk3': {2025: [1e6, 1e6, 1e6, 1e6, 1e6]},
    'AMT_CG_rt4': {2025: 0.25},
}


@pytest.mark.parametrize('reform, rvars, expected', [
    # nonitemizer: line 4 = AGI; line 6 = 100000 - 88100 = 11900;
    # line 9 = 0.26 * 11900 = 3094 is less than regular tax of 13449
    pytest.param(None,
                 {'MARS': 1, 'standard': 15750., 'c00100': 100000.,
                  'taxbc': 13449.},
                 (100000., 0., 13449.), id='nonitemizer no amt'),
    # nonitemizer: line 1a subtracts QBID and the Sch 1-A tip, overtime,
    # and auto loan interest deductions: 100000 - 5000 - 10000 - 3000
    # - 2000 = 80000, which is less than the exemption
    pytest.param(None,
                 {'MARS': 1, 'standard': 15750., 'c00100': 100000.,
                  'qbided': 5000., 'tip_income_deduction': 10000.,
                  'overtime_income_deduction': 3000.,
                  'auto_loan_interest_deduction': 2000., 'taxbc': 8000.},
                 (80000., 0., 8000.), id='sch 1-A deductions'),
    # joint itemizer: line 4 = 400000 - 60000 + 40000 (line 2a SALT)
    # - 5000 (line 2b refund) = 375000; line 6 = 375000 - 137000
    # = 238000; line 9 = 0.26 * 238000 = 61880 is less than regular
    # tax on 340000 of 67294
    pytest.param(None,
                 {'MARS': 2, 'c00100': 400000., 'c04470': 60000.,
                  'c18300': 40000., 'e00700': 5000., 'taxbc': 67294.},
                 (375000., 0., 67294.), id='itemizer no amt'),
    # joint itemizer with 100000 of line 2i ISO preference: line 4
    # = 400000 - 60000 + 40000 + 100000 = 480000; line 6 = 343000;
    # line 7 = 0.26 * 343000 + 0.02 * (343000 - 239100) = 91258;
    # line 11 = 91258 - 67294
    pytest.param(None,
                 {'MARS': 2, 'c00100': 400000., 'c04470': 60000.,
                  'c18300': 40000., 'cmbtp': 100000., 'taxbc': 67294.},
                 (480000., 23964., 91258.), id='itemizer iso preference'),
    # as above with a regular FTC of 2000 and no Form 6251 filed:
    # line 8 = 2000; line 10 = 67294 - 2000; line 11 unchanged
    pytest.param(None,
                 {'MARS': 2, 'c00100': 400000., 'c04470': 60000.,
                  'c18300': 40000., 'cmbtp': 100000., 'taxbc': 67294.,
                  'e07300': 2000.},
                 (480000., 23964., 91258.), id='regular ftc'),
    # as above with Form 6251 filed and an AMT FTC of 1000:
    # line 9 = 91258 - 1000; line 11 = 90258 - (67294 - 2000) = 24964
    pytest.param(None,
                 {'MARS': 2, 'c00100': 400000., 'c04470': 60000.,
                  'c18300': 40000., 'cmbtp': 100000., 'taxbc': 67294.,
                  'e07300': 2000., 'f6251': 1, 'e62900': 1000.},
                 (480000., 24964., 92258.), id='amt ftc'),
    # reform-only (pre-2017 law) medical add-back:
    # min(20000, 0.025 * 400000) = 10000 increases line 4 to 385000
    pytest.param(AMT_MEDICAL_REFORM,
                 {'MARS': 2, 'c00100': 400000., 'c04470': 60000.,
                  'c18300': 40000., 'c17000': 20000., 'e00700': 5000.,
                  'taxbc': 67294.},
                 (385000., 0., 67294.), id='reform medical add-back'),
    # nonitemizer with 300000 of line 2i ISO preference: line 4
    # = 1000000; line 5 = 88100 - 0.25 * (1000000 - 626350) < 0;
    # line 7 = 0.26 * 1000000 + 0.02 * (1000000 - 239100) = 275218;
    # line 11 = 275218 - 210192.75 (regular tax on 684250)
    pytest.param(None,
                 {'MARS': 1, 'standard': 15750., 'c00100': 700000.,
                  'cmbtp': 300000., 'taxbc': 210192.75},
                 (1e6, 65025.25, 275218.), id='exemption phased out'),
    # married filing separately with line 4 below the 900350 point at
    # which the exemption is fully phased out, so there is no line 4
    # add-on: line 4 = 400000 + 400000 of line 2i ISO preference;
    # line 5 = 68500 - 0.25 * (800000 - 626350) = 25087.5;
    # line 6 = 774912.5; line 7 = 0.26 * 774912.5 + 0.02 * (774912.5
    # - 119550) = 214584.5; line 11 = 214584.5 - 104203.75 (regular
    # tax on 384250)
    pytest.param(None,
                 {'MARS': 3, 'standard': 15750., 'c00100': 400000.,
                  'cmbtp': 400000., 'taxbc': 104203.75},
                 (800000., 110380.75, 214584.5),
                 id='separate exemption partly phased out'),
    # married filing separately with line 4 before the add-on of
    # 400000 + 600350 = 1000350: the line 4 instructions add the
    # lesser of 0.25 * (1000350 - 900350) = 25000 or 68500, so
    # line 4 = 1025350; line 5 = 0; line 7 = 0.26 * 1025350 + 0.02 *
    # (1025350 - 119550) = 284707; line 11 = 284707 - 104203.75
    pytest.param(None,
                 {'MARS': 3, 'standard': 15750., 'c00100': 400000.,
                  'cmbtp': 600350., 'taxbc': 104203.75},
                 (1025350., 180503.25, 284707.),
                 id='separate line 4 partial add-on'),
    # married filing separately with line 4 before the add-on of
    # 1200000: the line 4 instructions add the lesser of 0.25 *
    # (1200000 - 900350) = 74912.5 or 68500, so line 4 = 1268500;
    # line 7 = 0.28 * 1268500 - 2391 = 352789; line 11 = 352789
    # - 104203.75
    pytest.param(None,
                 {'MARS': 3, 'standard': 15750., 'c00100': 400000.,
                  'cmbtp': 800000., 'taxbc': 104203.75},
                 (1268500., 248585.25, 352789.),
                 id='separate line 4 full add-on'),
    # as above with the MFS exemption raised to 100000, which moves
    # the full phase-out point to 626350 + 100000 / 0.25 = 1026350:
    # the add-on is the lesser of 0.25 * (1200000 - 1026350)
    # = 43412.5 or 100000, so line 4 = 1243412.5; line 7 = 0.26 *
    # 1243412.5 + 0.02 * (1243412.5 - 119550) = 345764.5
    pytest.param(AMT_SEPARATE_EM_REFORM,
                 {'MARS': 3, 'standard': 15750., 'c00100': 400000.,
                  'cmbtp': 800000., 'taxbc': 104203.75},
                 (1243412.5, 241560.75, 345764.5),
                 id='reform separate exemption add-on'),
    # married filing separately under the 2026 OBBBA exemption
    # parameters, where the full phase-out point is 500000 + 70100 /
    # 0.5 = 640200 and the add-on rate is AMT_prt = 0.5: line 4
    # before the add-on is 700000, so the add-on is the lesser of 0.5
    # * (700000 - 640200) = 29900 or 70100 and line 4 = 729900;
    # line 7 = 0.26 * 729900 + 0.02 * (729900 - 119550) = 201981;
    # line 11 = 201981 - 104203.75
    pytest.param(AMT_PRT_REFORM,
                 {'MARS': 3, 'standard': 15750., 'c00100': 400000.,
                  'cmbtp': 300000., 'taxbc': 104203.75},
                 (729900., 97777.25, 201981.),
                 id='reform separate 50 percent add-on'),
    # under current law AMT_child_em_c_age is zero after 2017, so a
    # filer under age 18 with no earned income gets the full 88100
    # exemption: line 6 = max(0, 60000 - 88100) = 0; no AMT
    pytest.param(None,
                 {'MARS': 1, 'standard': 15750., 'c00100': 60000.,
                  'age_head': 15, 'taxbc': 5000.},
                 (60000., 0., 5000.), id='no kiddie exemption'),
    # reform-only IRC 59(j) age ceiling of 19 for a filer under age 18
    # with no earned income: line 5 = min(88100, 0 + 9550);
    # line 6 = 60000 - 9550 = 50450; line 7 = 0.26 * 50450 = 13117;
    # line 11 = 13117 - 5000
    pytest.param(AMT_CHILD_EM_C_AGE_REFORM,
                 {'MARS': 1, 'standard': 15750., 'c00100': 60000.,
                  'age_head': 15, 'taxbc': 5000.},
                 (60000., 8117., 13117.), id='reform kiddie exemption'),
    # Part III with 100000 of long-term gain and 150000 of ISO
    # preference: line 6 = 450000 - 88100 = 361900;
    # line 17 = 361900 - 100000 = 261900;
    # line 18 = 0.26 * 261900 + 0.02 * (261900 - 239100) = 68550;
    # line 21 = 0; line 30 = 100000 @ 15% = 15000;
    # line 38 = 83550 < line 39 = 0.26 * 361900 + 0.02 * 122800;
    # line 11 = 83550 - 52067 (regular tax on 284250)
    pytest.param(None,
                 {'MARS': 1, 'standard': 15750., 'c00100': 300000.,
                  'cmbtp': 150000., 'dwks10': 100000., 'dwks13': 100000.,
                  'dwks14': 184250., 'dwks21': 184250., 'taxbc': 52067.},
                 (450000., 31483., 83550.), id='part III 15 percent'),
    # Part III for joint filers with 60000 of long-term gain and 300000
    # of ISO preference: line 6 = 441500 - 137000 = 304500;
    # line 17 = 244500; line 18 = 0.26 * 244500 + 0.02 * 5400 = 63678;
    # line 21 = 96700 - 50000 = 46700 @ 0%; line 30 = 13300 @ 15%;
    # line 38 = 63678 + 1995 = 65673;
    # line 11 = 65673 - 7518 (regular tax on 110000)
    pytest.param(None,
                 {'MARS': 2, 'standard': 31500., 'c00100': 141500.,
                  'cmbtp': 300000., 'dwks10': 60000., 'dwks13': 60000.,
                  'dwks14': 50000., 'dwks21': 50000., 'taxbc': 7518.},
                 (441500., 58155., 65673.), id='part III zero percent'),
    # Part III with 600000 of long-term gain and 500000 of ISO
    # preference: line 5 = 0; line 6 = 1215750; line 17 = 615750;
    # line 18 = 0.26 * 615750 + 0.02 * 376650 = 167628;
    # line 29 = 533400 - 100000 = 433400 @ 15% = 65010;
    # line 33 = 166600 @ 20% = 33320; line 38 = 265958;
    # line 11 = 265958 - 115244 (regular tax on 700000)
    pytest.param(None,
                 {'MARS': 1, 'standard': 15750., 'c00100': 715750.,
                  'cmbtp': 500000., 'dwks10': 600000., 'dwks13': 600000.,
                  'dwks14': 100000., 'dwks21': 100000., 'taxbc': 115244.},
                 (1215750., 150714., 265958.), id='part III 20 percent'),
    # reform-only fourth bracket taxes long-term gain stacked above
    # 1000000 of taxable income at 25%: with 1200000 of long-term gain
    # and 500000 of ISO preference, line 6 = 1815750; line 17 = 615750;
    # line 18 = 167628; line 28 = 100000; line 30 = 433400 @ 15%
    # = 65010; line 33 = 766600 @ 20% = 153320; line 33 occupies
    # taxable income from 533400 to 1300000, so
    # (0.25 - 0.20) * (1300000 - 1000000) = 15000; line 38 = 400958;
    # line 11 = 400958 - 235244 (regular tax on 1300000)
    pytest.param(AMT_CG_BRK3_REFORM,
                 {'MARS': 1, 'standard': 15750., 'c00100': 1315750.,
                  'cmbtp': 500000., 'dwks10': 1.2e6, 'dwks13': 1.2e6,
                  'dwks14': 100000., 'dwks21': 100000., 'taxbc': 235244.},
                 (1815750., 165714., 400958.), id='reform fourth bracket'),
    # Part III with 30000 of unrecaptured section 1250 gain (see the
    # test_GainsTax section 1250 case) and 200000 of ISO preference:
    # line 6 = 515750 - 88100 = 427650; line 15 = 100000;
    # line 17 = 327650; line 18 = 0.26 * 327650 + 0.02 * 88550 = 86960;
    # line 30 = 70000 @ 15% = 10500; line 36 = 30000 @ 25% = 7500;
    # line 38 = 104960; line 11 = 104960 - 59063
    pytest.param(None,
                 {'MARS': 1, 'standard': 15750., 'c00100': 315750.,
                  'cmbtp': 200000., 'dwks10': 100000., 'dwks13': 70000.,
                  'dwks14': 230000., 'dwks21': 200000., 'e24515': 30000.,
                  'taxbc': 59063.},
                 (515750., 45897., 104960.), id='part III section 1250'),
    # section 68 reduction undone (IRC 56(b)(1)(E)): 140000 of itemized
    # deductions, of which 4000 is disallowed for the regular tax only;
    # line 4 = 900000 - 136000 - 4000 + 300000 = 1060000;
    # line 6 = 1060000 - 137000 = 923000;
    # line 7 = 0.26 * 923000 + 0.02 * (923000 - 239100) = 253658
    # (test case from PR 3235)
    pytest.param(None,
                 {'MARS': 2, 'c00100': 900000., 'c04470': 136000.,
                  'c21040': 4000., 'cmbtp': 300000., 'taxbc': 200000.},
                 (1060000., 53658., 253658.), id='section 68 undone'),
])
def test_AMT(call_calcfunc, reform, rvars, expected):
    """
    Tests the AMT function against 2025 Form 6251
    """
    actual = call_calcfunc('AMT', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# NetInvIncTax
# ----------------------------------------------------------------------


# NetInvIncTax test cases use the 2025 current-law values, which match
# 2025 Form 8960: a 0.038 rate (line 17) and a threshold (line 14) of
# 200000 (250000 when married filing jointly or a qualifying surviving
# spouse and 125000 when married filing separately).  The e02000 and
# e26270 values differ so that the line 4b adjustment is nonzero.
NIIT_INCOME = {'e00300': 10000., 'e00600': 5000., 'e02000': 20000.,
               'e26270': 5000., 'c01000': 15000.}
NIIT_PT_TAXED_REFORM = {'NIIT_PT_taxed': {2025: True}}


@pytest.mark.parametrize('reform, rvars, expected', [
    # line 8 = 10000 + 5000 + (20000 - 5000) + 15000 = 45000;
    # line 15 = 100000; line 16 = min(45000, 100000);
    # line 17 = 0.038 * 45000
    pytest.param(None, {**NIIT_INCOME, 'MARS': 1, 'c00100': 300000.},
                 1710., id='nii below excess'),
    # reform-only NIIT_PT_taxed drops the line 4b adjustment, so line 12
    # rises by e26270 and the tax by 0.038 * 5000
    pytest.param(NIIT_PT_TAXED_REFORM,
                 {**NIIT_INCOME, 'MARS': 1, 'c00100': 300000.},
                 1900., id='reform pt taxed'),
    # modified AGI at the line 14 threshold: line 15 is zero
    pytest.param(None, {**NIIT_INCOME, 'MARS': 1, 'c00100': 200000.},
                 0., id='magi at threshold'),
    # line 15 = 10000 below line 12 = 45000: 0.038 * 10000
    pytest.param(None, {**NIIT_INCOME, 'MARS': 1, 'c00100': 210000.},
                 380., id='excess below nii'),
    # line 5a includes capital gain distributions reported directly on
    # Form 1040 line 7 (e01100): line 8 = 10000; line 15 = 110000;
    # 0.038 * 10000
    pytest.param(None, {'MARS': 1, 'e01100': 10000., 'c00100': 310000.},
                 380., id='capital gain distributions'),
    # negative investment income is floored at zero by line 12
    pytest.param(None,
                 {'MARS': 1, 'e02000': -50000., 'c01000': -3000.,
                  'c00100': 300000.},
                 0., id='negative nii'),
    # joint filers: line 15 = 270000 - 250000; 0.038 * 20000
    pytest.param(None, {**NIIT_INCOME, 'MARS': 2, 'c00100': 270000.},
                 760., id='joint threshold'),
    # qualifying surviving spouse uses the joint threshold
    pytest.param(None, {**NIIT_INCOME, 'MARS': 5, 'c00100': 270000.},
                 760., id='surviving spouse threshold'),
    # married filing separately: line 15 = 150000 - 125000;
    # 0.038 * 25000
    pytest.param(None, {**NIIT_INCOME, 'MARS': 3, 'c00100': 150000.},
                 950., id='separate threshold'),
])
def test_NetInvIncTax(call_calcfunc, reform, rvars, expected):
    """
    Tests the NetInvIncTax function against 2025 Form 8960 lines 12-17:
    the tax is the line 17 rate applied to the lesser of net investment
    income (line 12) and the excess of modified AGI over the
    MARS-indexed line 14 threshold (line 15)
    """
    actual = call_calcfunc('NetInvIncTax', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# F2441
# ----------------------------------------------------------------------


# F2441 test cases use the 2025 current-law values, which match 2025
# Form 2441 Part II: a line 3 expense limit of 3000 per qualifying
# person for at most two persons, and a line 8 decimal amount of 0.35
# that is reduced by 0.01 for each 2000 (or fraction thereof) of AGI
# above 15000, but not below 0.20.  The exact flag selects the form's
# whole-step rounding.  The line 10 Credit Limit Worksheet amount is
# the Form 1040 line 18 tax less the Sch 3 line 1 foreign tax credit.
# The second phase-down (CDCC_ps2, CDCC_po2_step_size, and
# CDCC_po2_rate_min), which begins in 2026, is inert in 2025, as is the
# reform-only CDCC_refundable switch.  The returned tuple is
# (c32800, c07180, CDCC_refund), which are Form 2441 line 3, Form 2441
# line 11, and the refundable credit amount.
CDCC_PS2_REFORM = {
    'CDCC_ps2': {2025: [75000, 150000, 75000, 75000, 75000]},
    'CDCC_po2_step_size': {2025: [2000, 4000, 2000, 2000, 2000]},
    'CDCC_po2_rate_min': {2025: 0.},
}
CDCC_REFUNDABLE_REFORM = {'CDCC_refundable': {2025: True}}


@pytest.mark.parametrize('reform, rvars, expected', [
    # line 3 = min(5000, 3000); line 6 = 3000; line 8 = 0.35 - 0.01 *
    # ceil((40000 - 15000) / 2000) = 0.22; line 9a = 0.22 * 3000 = 660
    pytest.param(None,
                 {'MARS': 1, 'f2441': 1, 'e32800': 5000., 'exact': 1,
                  'earned_p': 40000., 'c00100': 40000., 'c05800': 5000.},
                 (3000., 660., 0.), id='one person'),
    # line 3 = min(10000, 2 * 3000); line 8 = 0.35 at AGI of 15000;
    # line 9a = 0.35 * 6000 = 2100
    pytest.param(None,
                 {'MARS': 4, 'f2441': 3, 'e32800': 10000., 'exact': 1,
                  'earned_p': 15000., 'c00100': 15000., 'c05800': 5000.},
                 (6000., 2100., 0.), id='three persons capped at two'),
    # as above, but line 11 is limited to the line 10 tax of 1000
    pytest.param(None,
                 {'MARS': 4, 'f2441': 2, 'e32800': 10000., 'exact': 1,
                  'earned_p': 15000., 'c00100': 15000., 'c05800': 1000.},
                 (6000., 1000., 0.), id='tax limit'),
    # line 10 = 1000 - 400 foreign tax credit
    pytest.param(None,
                 {'MARS': 4, 'f2441': 2, 'e32800': 10000., 'exact': 1,
                  'earned_p': 15000., 'c00100': 15000., 'c05800': 1000.,
                  'e07300': 400.},
                 (6000., 600., 0.), id='foreign tax credit'),
    # AGI of 16000 is in the first 2000 step above 15000:
    # line 8 = 0.35 - 0.01 = 0.34; line 9a = 0.34 * 3000 = 1020
    pytest.param(None,
                 {'MARS': 1, 'f2441': 1, 'e32800': 3000., 'exact': 1,
                  'earned_p': 16000., 'c00100': 16000., 'c05800': 5000.},
                 (3000., 1020., 0.), id='exact rounding'),
    # without exact rounding: line 8 = 0.35 - 0.01 * 0.5 = 0.345;
    # line 9a = 0.345 * 3000 = 1035
    pytest.param(None,
                 {'MARS': 1, 'f2441': 1, 'e32800': 3000., 'exact': 0,
                  'earned_p': 16000., 'c00100': 16000., 'c05800': 5000.},
                 (3000., 1035., 0.), id='no exact rounding'),
    # joint filers: line 6 is limited by the spouse's line 5 earned
    # income of 4000; line 8 = 0.20 at AGI of 100000; 0.20 * 4000
    pytest.param(None,
                 {'MARS': 2, 'f2441': 2, 'e32800': 8000., 'exact': 1,
                  'earned_p': 96000., 'earned_s': 4000., 'c00100': 100000.,
                  'c05800': 10000.},
                 (6000., 800., 0.), id='joint spouse earnings limit'),
    # joint filers: a spouse with no earned income makes line 6 zero
    pytest.param(None,
                 {'MARS': 2, 'f2441': 1, 'e32800': 3000., 'exact': 1,
                  'earned_p': 50000., 'c00100': 50000., 'c05800': 5000.},
                 (3000., 0., 0.), id='joint spouse no earnings'),
    # unmarried filers: line 5 is the line 4 amount, so line 6 =
    # min(3000, 2000); line 8 = 0.35; 0.35 * 2000
    pytest.param(None,
                 {'MARS': 4, 'f2441': 1, 'e32800': 3000., 'exact': 1,
                  'earned_p': 2000., 'c00100': 12000., 'c05800': 5000.},
                 (3000., 700., 0.), id='taxpayer earnings limit'),
    # reform second phase-down for joint filers: line 8 = 0.20 - 0.01 *
    # ceil((170000 - 150000) / 4000) = 0.15; 0.15 * 6000
    pytest.param(CDCC_PS2_REFORM,
                 {'MARS': 2, 'f2441': 2, 'e32800': 6000., 'exact': 1,
                  'earned_p': 85000., 'earned_s': 85000.,
                  'c00100': 170000., 'c05800': 20000.},
                 (6000., 900., 0.), id='reform second phase-down'),
    # reform second phase-down without exact rounding: line 8 = 0.20 -
    # 0.01 * (171000 - 150000) / 4000 = 0.1475; 0.1475 * 6000
    pytest.param(CDCC_PS2_REFORM,
                 {'MARS': 2, 'f2441': 2, 'e32800': 6000., 'exact': 0,
                  'earned_p': 85500., 'earned_s': 85500.,
                  'c00100': 171000., 'c05800': 20000.},
                 (6000., 885., 0.), id='reform second phase-down smoothed'),
    # reform second phase-down for a single filer: line 8 = max(0,
    # 0.20 - 0.01 * ceil((150000 - 75000) / 2000))
    pytest.param(CDCC_PS2_REFORM,
                 {'MARS': 1, 'f2441': 1, 'e32800': 3000., 'exact': 1,
                  'earned_p': 150000., 'c00100': 150000.,
                  'c05800': 30000.},
                 (3000., 0., 0.), id='reform second phase-down to zero'),
    # reform refundable credit: the full line 9a amount of
    # 0.35 * 3000 = 1050 is refundable despite zero tax
    pytest.param(CDCC_REFUNDABLE_REFORM,
                 {'MARS': 4, 'f2441': 1, 'e32800': 3000., 'exact': 1,
                  'earned_p': 12000., 'c00100': 12000.},
                 (3000., 0., 1050.), id='reform refundable'),
])
def test_F2441(call_calcfunc, reform, rvars, expected):
    """
    Tests the F2441 function against 2025 Form 2441 Part II logic
    """
    actual = call_calcfunc('F2441', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# EITCamount
# ----------------------------------------------------------------------


# Note on EITCamount and EITC function testing:
#
# EITC test cases use the 2025 current-law EITC parameters, which match
# the 2025 Form 1040 instructions (EIC Worksheet A and the EIC Table) and
# Pub 596, indexed by the number of qualifying children (0, 1, 2, 3+):
#   phase-in rate  = [0.0765, 0.34, 0.40, 0.45]
#   maximum credit = [649, 4328, 7152, 8046]
#   phase-out start = [10620, 23350, 23350, 23350]
#     (plus [7110, 7120, 7120, 7120] when married filing jointly)
#   phase-out rate = [0.0765, 0.1598, 0.2106, 0.2106]
#   investment income limit = 11950
#
# The expected values are computed from the statutory formula (IRC §32) at
# the exact income amount, so they differ slightly from the EIC Table, which
# evaluates the formula at the midpoint of each $50 income band and rounds
# to whole dollars.


@pytest.mark.parametrize('basic_frac, earnings, agi, expected', [
    # phase-in: 0.45 * 10000
    pytest.param(0., 10000., 10000., 4500., id='phase-in'),
    # plateau: min(0.45 * 20000, 8046)
    pytest.param(0., 20000., 20000., 8046., id='plateau'),
    # phase-out: 8046 - 0.2106 * (30000 - 23350)
    pytest.param(0., 30000., 30000., 6645.51, id='phase-out'),
    # EIC Worksheet A line 6: AGI above the phase-out start, so the
    # smaller of the earned-income credit (4500) and the AGI credit
    # (6645.51) is allowed
    pytest.param(0., 10000., 30000., 4500., id='AGI above earnings'),
    # earnings credit (6645.51) is smaller than the AGI credit (8046)
    pytest.param(0., 30000., 20000., 6645.51, id='earnings above AGI'),
    # 8046 - 0.2106 * (70000 - 23350) < 0
    pytest.param(0., 70000., 70000., 0., id='phased out'),
    # zero earnings under current law
    pytest.param(0., 0., 0., 0., id='zero earnings'),
    # reform: 0.5 * 8046 paid at zero earnings
    pytest.param(0.5, 0., 0., 4023., id='basic_frac zero earnings'),
    # reform phase-in: 0.5 * 8046 + (1 - 0.5) * 0.45 * 10000
    pytest.param(0.5, 10000., 10000., 6273., id='basic_frac phase-in'),
    # reform phase-in capped at the maximum credit:
    # min(4023 + 0.5 * 0.45 * 20000, 8046)
    pytest.param(0.5, 20000., 20000., 8046., id='basic_frac plateau'),
    # reform phase-out is unaffected by basic_frac
    pytest.param(0.5, 30000., 30000., 6645.51, id='basic_frac phase-out'),
])
def test_EITCamount(basic_frac, earnings, agi, expected):
    """
    Tests the EITCamount function using the 2025 EITC parameters for a
    filer with three or more qualifying children who is not married
    filing jointly, including reforms that pay a fraction (basic_frac)
    of the maximum credit at zero earnings
    """
    # call the pure Python function wrapped by the JIT decorator so that
    # its code is measured by the coverage report
    eitc_amount = calcfunctions.EITCamount.py_func
    actual = eitc_amount(basic_frac, 0.45, earnings, 8046.,
                         23350., agi, 0.2106)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# EITC
# ----------------------------------------------------------------------


# Read the "Note on EITCamount and EITC function testing" above,
# just below the EITCamount banner comment.


@pytest.mark.parametrize('rvars, expected', [
    # three children: min(0.45 * 20000, 8046)
    pytest.param({'MARS': 4, 'EIC': 3, 'earned': 20000.,
                  'c00100': 20000.}, 8046., id='three children plateau'),
    # one child: 4328 - 0.1598 * (30000 - 23350)
    pytest.param({'MARS': 1, 'EIC': 1, 'earned': 30000.,
                  'c00100': 30000.}, 3265.33, id='one child phase-out'),
    # two children, joint: phase-out start = 23350 + 7120 = 30470;
    # 7152 - 0.2106 * (40000 - 30470)
    pytest.param({'MARS': 2, 'EIC': 2, 'earned': 40000.,
                  'c00100': 40000.}, 5144.982, id='two children joint'),
    # no children, age 30: 0.0765 * 8000
    pytest.param({'MARS': 1, 'EIC': 0, 'age_head': 30, 'earned': 8000.,
                  'c00100': 8000.}, 612., id='no children'),
    # Pub 596 rule 11: no children and under age 25
    pytest.param({'MARS': 1, 'EIC': 0, 'age_head': 22, 'earned': 8000.,
                  'c00100': 8000.}, 0., id='no children under 25'),
    # Pub 596 rule 11: no children and over age 64
    pytest.param({'MARS': 1, 'EIC': 0, 'age_head': 70, 'earned': 8000.,
                  'c00100': 8000.}, 0., id='no children over 64'),
    # Pub 596 rule 11: joint filers need only one spouse aged 25-64:
    # 0.0765 * 8000
    pytest.param({'MARS': 2, 'EIC': 0, 'age_head': 22, 'age_spouse': 30,
                  'earned': 8000., 'c00100': 8000.}, 612.,
                 id='no children joint one spouse eligible'),
    # Pub 596 rule 3: a separated spouse filing separately may claim
    # the credit, using the non-joint phase-out start: min(0.34 * 15000,
    # 4328)
    pytest.param({'MARS': 3, 'EIC': 1, 'earned': 15000.,
                  'c00100': 15000.}, 4328., id='separate'),
    # Pub 596 rule 10: a filer claimed as a dependent cannot claim
    pytest.param({'MARS': 1, 'EIC': 1, 'DSI': 1, 'earned': 15000.,
                  'c00100': 15000.}, 0., id='dependent'),
    # Pub 596 rule 6: investment income 11950 is not above the limit:
    # 8046 - 0.2106 * (31950 - 23350)
    pytest.param({'MARS': 4, 'EIC': 3, 'earned': 20000.,
                  'c00100': 31950., 'e00300': 11950.}, 6234.84,
                 id='investment income at limit'),
    # Pub 596 rule 6: taxable interest above the limit
    pytest.param({'MARS': 4, 'EIC': 3, 'earned': 20000.,
                  'c00100': 32000., 'e00300': 12000.}, 0.,
                 id='interest above limit'),
    # Pub 596 rule 6: capital gain net income above the limit
    pytest.param({'MARS': 4, 'EIC': 3, 'earned': 20000.,
                  'c00100': 33000., 'c01000': 13000.}, 0.,
                 id='capital gain above limit'),
    # Pub 596 rule 6: capital gain distributions reported directly on
    # Form 1040 line 7 (e01100) above the limit
    pytest.param({'MARS': 4, 'EIC': 3, 'earned': 20000.,
                  'c00100': 33000., 'e01100': 13000.}, 0.,
                 id='capital gain distributions above limit'),
    # Pub 596 rule 11: joint filers with neither spouse aged 25-64
    pytest.param({'MARS': 2, 'EIC': 0, 'age_head': 22, 'age_spouse': 70,
                  'earned': 8000., 'c00100': 8000.}, 0.,
                 id='no children joint neither spouse eligible'),
    # Not on the form: claiming probability is 1.03 * (3265.33 / 4328)
    # = 0.7771, so the credit is claimed when credit_claim_urn is 0.7
    # (compare the one child phase-out case above)
    pytest.param({'MARS': 1, 'EIC': 1, 'earned': 30000.,
                  'c00100': 30000., 'credit_claim_urn': 0.7}, 3265.33,
                 id='claimed'),
    # Not on the form: the credit is not claimed when credit_claim_urn
    # is 0.8, which exceeds the 0.7771 claiming probability
    pytest.param({'MARS': 1, 'EIC': 1, 'earned': 30000.,
                  'c00100': 30000., 'credit_claim_urn': 0.8}, 0.,
                 id='not claimed'),
    # Not on the form: claiming probability is 1.03 * max(0.4, 76.5 / 649)
    # = 0.412, so a 0.0765 * 1000 credit is not claimed when
    # credit_claim_urn is 0.5
    pytest.param({'MARS': 1, 'EIC': 0, 'age_head': 30, 'earned': 1000.,
                  'c00100': 1000., 'credit_claim_urn': 0.5}, 0.,
                 id='not claimed minimum probability'),
])
def test_EITC(call_calcfunc, rvars, expected):
    """
    Tests the EITC function against 2025 EIC logic
    """
    actual = call_calcfunc('EITC', **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


def test_EITC_2021_joint_no_children(call_calcfunc):
    """
    Tests that the 2021 phase-out for a childless joint filer starts at
    17560 (Rev. Proc. 2021-23): 1502 - 0.153 * (20000 - 17560)
    """
    actual = call_calcfunc('EITC', year=2021, MARS=2, EIC=0,
                           age_head=40, age_spouse=40, earned=20000.,
                           earned_p=20000., c00100=20000.)
    assert np.allclose(actual, 1128.68), f'{actual} != 1128.68'


EITC_INDIV_REFORM = {'EITC_indiv': {2025: True}}


@pytest.mark.parametrize('reform, rvars, expected', [
    # current law: joint phase-out start = 23350 + 7120 = 30470, so the
    # filing-unit credit is min(0.34 * 30000, 4328)
    pytest.param(None, {'MARS': 2, 'EIC': 1, 'earned': 30000.,
                        'earned_p': 20000., 'earned_s': 10000.,
                        'c00100': 30000.}, 4328., id='joint'),
    # reform: per-spouse credits min(0.34 * 20000, 4328) = 4328 and
    # min(0.34 * 10000, 4328) = 3400 are summed
    pytest.param(EITC_INDIV_REFORM,
                 {'MARS': 2, 'EIC': 1, 'earned': 30000.,
                  'earned_p': 20000., 'earned_s': 10000.,
                  'c00100': 30000.}, 7728., id='reform joint individual'),
    # reform: per-spouse credits apply only to joint filers
    pytest.param(EITC_INDIV_REFORM,
                 {'MARS': 1, 'EIC': 1, 'earned': 30000.,
                  'earned_p': 30000., 'c00100': 30000.}, 3265.33,
                 id='reform single'),
])
def test_EITC_reform(call_calcfunc, reform, rvars, expected):
    """
    Tests the EITC function under the reform-only EITC_indiv switch
    """
    actual = call_calcfunc('EITC', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# CTCNewAmount
# ----------------------------------------------------------------------


# CTCNewAmount returns the new refundable child credit before any refund
# limit (new_credit) and the part of it claimed by the ODC (odc_claim).
#
# The 2021 cases use 2021 current-law (ARPA) parameters for a head of
# household with three children under 6: the ARPA increase is
# 3 * (1000 + 600) = 4800, the tentative CTC (line5) is 3 * 2000 = 6000,
# and the tentative ODC (line7) is 500 per other dependent.  The increase
# phases out at a 0.05 rate above 112500 (CTC_new_ps), with the reduction
# capped at 0.05 * (200000 - 112500) = 4375, which leaves 425.  Above
# 200000 (CTC_ps), a second 0.05 reduction applies first to line5 + line7
# and then to the increase, and the ODC has first claim on what remains.
CTCNA_HOH3 = {'MARS': 4, 'childnum': 3, 'nu06': 3, 'line5': 6000.}
CTCNA_NOT_REFUNDABLE_REFORM = {'CTC_is_refundable': {2021: False}}


@pytest.mark.parametrize('reform, rvars, expected', [
    pytest.param(None, {'MARS': 4, 'line7': 500., 'c00100': 325000.},
                 (0., 0.), id='no children'),
    pytest.param(None, {**CTCNA_HOH3, 'c00100': 100000.},
                 (4800., 0.), id='below CTC_new_ps'),
    # negative AGI does not reduce the credit when there is no phase-in
    pytest.param(None, {**CTCNA_HOH3, 'c00100': -5000.},
                 (4800., 0.), id='negative AGI'),
    # 4800 - 0.05 * (150100 - 112500)
    pytest.param(None, {**CTCNA_HOH3, 'c00100': 150100.},
                 (2920., 0.), id='above CTC_new_ps smoothed'),
    # excess 37600 rounded up to 38000: 4800 - 0.05 * 38000
    pytest.param(None, {**CTCNA_HOH3, 'c00100': 150100., 'exact': 1},
                 (2900., 0.), id='above CTC_new_ps exact'),
    # 4800 - 4375, with AGI equal to CTC_ps
    pytest.param(None, {**CTCNA_HOH3, 'line7': 500., 'c00100': 200000.},
                 (425., 0.), id='reduction at cap'),
    # one child age 6+: 1000 - 4375 < 0, so there is no credit for the
    # ODC to claim
    pytest.param(None,
                 {'MARS': 4, 'childnum': 1, 'line5': 2000., 'line7': 500.,
                  'c00100': 325000.},
                 (0., 0.), id='zero below CTC_ps'),
    # 6500 - 0.05 * 100000 = 1500 remains, which covers the 500 ODC
    pytest.param(None, {**CTCNA_HOH3, 'line7': 500., 'c00100': 300000.},
                 (425., 0.), id='ODC covered'),
    # 6500 - 0.05 * 125500 = 225 remains: ODC claims 500 - 225
    pytest.param(None, {**CTCNA_HOH3, 'line7': 500., 'c00100': 325500.},
                 (425., 275.), id='ODC partly covered smoothed'),
    # excess 125500 rounded up to 126000: 6500 - 0.05 * 126000 = 200
    # remains: ODC claims 500 - 200
    pytest.param(None,
                 {**CTCNA_HOH3, 'line7': 500., 'c00100': 325500.,
                  'exact': 1},
                 (425., 300.), id='ODC partly covered exact'),
    # 6500 - 0.05 * 130000 = 0 remains: ODC claims min(425, 500)
    pytest.param(None, {**CTCNA_HOH3, 'line7': 500., 'c00100': 330000.},
                 (425., 425.), id='ODC claims all'),
    # 7000 - 0.05 * 145000 = -250, so the credit is 425 - 250, all of
    # which is claimed by the 1000 ODC
    pytest.param(None, {**CTCNA_HOH3, 'line7': 1000., 'c00100': 345000.},
                 (175., 175.), id='ODC claims all of reduced credit'),
    # 6500 - 0.05 * 140000 = -500, which exceeds the 425 credit
    pytest.param(None, {**CTCNA_HOH3, 'line7': 500., 'c00100': 340000.},
                 (0., 0.), id='fully phased out'),
    # same as the ODC partly covered smoothed case above, except that
    # the ODC has no claim when the CTC is not refundable
    pytest.param(CTCNA_NOT_REFUNDABLE_REFORM,
                 {**CTCNA_HOH3, 'line7': 500., 'c00100': 325500.},
                 (425., 0.), id='reform CTC not refundable'),
])
def test_CTCNewAmount_2021(call_calcfunc, reform, rvars, expected):
    """
    Tests the CTCNewAmount function using 2021 policy parameters
    """
    actual = call_calcfunc('CTCNewAmount', reform=reform, year=2021, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# The 2025 cases are for a single filer with one child age 6+ under
# reforms that do not have the ARPA-style structure (that is, CTC_new_prt
# is zero or CTC_new_ps is not below the 200000 CTC_ps), so there is
# neither a cap on the CTC_new_ps phase-out nor a CTC_ps phase-out.
CTCNA_PHASEIN_REFORM = {
    'CTC_new_c': {2025: 1000},
    'CTC_new_rt': {2025: 0.15},
}
CTCNA_HIGH_PS_REFORM = {
    'CTC_new_c': {2025: 1000},
    'CTC_new_for_all': {2025: True},
    'CTC_new_ps': {2025: [250000, 250000, 250000, 250000, 250000]},
    'CTC_new_prt': {2025: 0.05},
    'CTC_is_refundable': {2025: True},
}


@pytest.mark.parametrize('reform, agi, expected', [
    # 2025 current law: no new credit
    pytest.param(None, 50000., (0., 0.), id='current law'),
    # min(0.15 * 5000, 1000)
    pytest.param(CTCNA_PHASEIN_REFORM, 5000., (750., 0.), id='phase-in'),
    # min(0.15 * 50000, 1000)
    pytest.param(CTCNA_PHASEIN_REFORM, 50000., (1000., 0.),
                 id='phased in'),
    # AGI is floored at zero in the phase-in
    pytest.param(CTCNA_PHASEIN_REFORM, -5000., (0., 0.),
                 id='phase-in negative AGI'),
    # zero CTC_new_prt: no reduction at any AGI
    pytest.param(CTCNA_PHASEIN_REFORM, 500000., (1000., 0.),
                 id='no phase-out'),
    # 1000 - 0.05 * (260000 - 250000), and the ODC has no claim even
    # though 0.05 * (260000 - 200000) = 3000 exceeds line5 + line7
    pytest.param(CTCNA_HIGH_PS_REFORM, 260000., (500., 0.),
                 id='high CTC_new_ps'),
    # 1000 - 0.05 * (300000 - 250000) < 0
    pytest.param(CTCNA_HIGH_PS_REFORM, 300000., (0., 0.),
                 id='high CTC_new_ps phased out'),
])
def test_CTCNewAmount_2025(call_calcfunc, reform, agi, expected):
    """
    Tests the CTCNewAmount function using 2025 policy parameters
    """
    actual = call_calcfunc('CTCNewAmount', reform=reform, MARS=1,
                           childnum=1, line5=2200., line7=500., c00100=agi)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# ChildDepTaxCredit
# ----------------------------------------------------------------------


# ChildDepTaxCredit test cases use the 2025 current-law values, which
# match the 2025 Schedule 8812: a 2200 child tax credit per qualifying
# child (line 5), a 500 credit for other dependents (line 7), and a
# phase-out of 0.05 times modified AGI above 200000 (400000 when
# married filing jointly) that on the form is first rounded up to the
# next multiple of 1000 (line 10).  The exact flag selects that
# rounding.  Schedule 8812 line 14 reports only the total nonrefundable
# credit; Tax-Calculator splits it between CTC and ODC in proportion to
# lines 5 and 7, except under CTC_is_refundable, where ODC comes first
# as on 2021 Schedule 8812 line 14a.  The returned tuple is (c07220,
# odc, codtc_limited).  The reform-only CTC_include17 and
# CTC_is_refundable switches are both false under 2025 current law.
# Under the reform-only ODC_is_refundable switch, the ODC share of line
# 12 is not limited by tax liability and only the CTC share is subject
# to line 14.
CTC_INCLUDE17_REFORM = {'CTC_include17': {2025: True}}
CTC_REFUNDABLE_REFORM = {'CTC_is_refundable': {2025: True}}
ODC_REFUNDABLE_REFORM = {'ODC_is_refundable': {2025: True}}


@pytest.mark.parametrize('reform, rvars, expected', [
    # line 5 = 2 * 2200 = 4400; line 14 = min(4400, 10000)
    pytest.param(None, {'MARS': 2, 'num': 2, 'XTOT': 4, 'n24': 2,
                        'c00100': 100000., 'c05800': 10000.},
                 (4400., 0., 0.), id='two children'),
    # line 14 = min(4400, 3000) = 3000; 1400 left for Part II
    pytest.param(None, {'MARS': 2, 'num': 2, 'XTOT': 4, 'n24': 2,
                        'c00100': 100000., 'c05800': 3000.},
                 (3000., 0., 1400.), id='tax limited'),
    # line 5 = 2200; line 7 = 500 * (3 - 1 - 1) = 500; line 14 = 2700
    pytest.param(None, {'MARS': 4, 'num': 1, 'XTOT': 3, 'n24': 1,
                        'c00100': 60000., 'c05800': 5000.},
                 (2200., 500., 0.), id='child and other dependent'),
    # line 14 = min(2700, 1000) = 1000, split 2200:500 between CTC and
    # ODC as 814.8148 and 185.1852; 1700 left for Part II
    pytest.param(None, {'MARS': 4, 'num': 1, 'XTOT': 3, 'n24': 1,
                        'c00100': 30000., 'c05800': 1000.},
                 (1000. * 2200. / 2700., 1000. * 500. / 2700., 1700.),
                 id='child and other dependent tax limited'),
    # a 17-year-old is not a qualifying child, but is an other
    # dependent: line 7 = 500 * (3 - 0 - 2)
    pytest.param(None, {'MARS': 2, 'num': 2, 'XTOT': 3, 'nu18': 1,
                        'c00100': 80000., 'c05800': 5000.},
                 (0., 500., 0.), id='other dependent age 17'),
    # line 10 = 16000 after rounding 15500 up; line 11 = 800;
    # line 12 = 2200 - 800
    pytest.param(None, {'MARS': 1, 'num': 1, 'XTOT': 2, 'n24': 1,
                        'c00100': 215500., 'c05800': 40000., 'exact': 1},
                 (1400., 0., 0.), id='phase-out exact'),
    # without rounding: 2200 - 0.05 * 15500
    pytest.param(None, {'MARS': 1, 'num': 1, 'XTOT': 2, 'n24': 1,
                        'c00100': 215500., 'c05800': 40000.},
                 (1425., 0., 0.), id='phase-out smoothed'),
    # line 11 = 0.05 * 100000 = 5000 exceeds line 8 = 2200
    pytest.param(None, {'MARS': 2, 'num': 2, 'XTOT': 3, 'n24': 1,
                        'c00100': 500000., 'c05800': 100000.},
                 (0., 0., 0.), id='phased out'),
    # Credit Limit Worksheet A: 5000 - (1000 + 1500 + 500) = 2000;
    # line 14 = min(4400, 2000); 2400 left for Part II
    pytest.param(None, {'MARS': 2, 'num': 2, 'XTOT': 4, 'n24': 2,
                        'c00100': 100000., 'c05800': 5000., 'c07180': 1000.,
                        'c07230': 1500., 'e07240': 500.},
                 (2000., 0., 2400.), id='other credits limit'),
    # reform: a 17-year-old is a qualifying child, so line 5 = 2200 and
    # line 7 = 500 * (3 - 1 - 2) = 0 (compare the age 17 case above)
    pytest.param(CTC_INCLUDE17_REFORM,
                 {'MARS': 2, 'num': 2, 'XTOT': 3, 'nu18': 1,
                  'age_head': 40, 'age_spouse': 40,
                  'c00100': 80000., 'c05800': 5000.},
                 (2200., 0., 0.), id='reform include age 17'),
    # reform: the line 12 amount of 2700 is not limited by the 1000 of
    # tax, so nothing is left for Part II (compare the tax limited
    # child and other dependent case above)
    pytest.param(CTC_REFUNDABLE_REFORM,
                 {'MARS': 4, 'num': 1, 'XTOT': 3, 'n24': 1,
                  'c00100': 30000., 'c05800': 1000.},
                 (2200., 500., 0.), id='reform refundable'),
    # reform: line 11 = 0.05 * 30000 = 1500; line 12 = 2700 - 1500 =
    # 1200, of which ODC gets 500 first (2021 Sch 8812 line 14a) and
    # the refundable CTC gets the remaining 700 (line 14b)
    pytest.param(CTC_REFUNDABLE_REFORM,
                 {'MARS': 4, 'num': 1, 'XTOT': 3, 'n24': 1,
                  'c00100': 230000., 'c05800': 40000.},
                 (700., 500., 0.), id='reform refundable phase-out'),
    # reform: line 7 = 500 is not limited by the 100 of tax, so the full
    # 500 ODC is available for refund in IITAX (compare odc of 100 and
    # codtc_limited of 400 under current law)
    pytest.param(ODC_REFUNDABLE_REFORM,
                 {'MARS': 1, 'num': 1, 'XTOT': 2,
                  'c00100': 17100., 'c05800': 100.},
                 (0., 500., 0.), id='reform ODC refundable'),
    # reform: line 12 = 2700, of which ODC gets 500 not limited by tax
    # and CTC gets min(2200, 1000) = 1000, leaving 1200 for Part II
    pytest.param(ODC_REFUNDABLE_REFORM,
                 {'MARS': 4, 'num': 1, 'XTOT': 3, 'n24': 1,
                  'c00100': 30000., 'c05800': 1000.},
                 (1000., 500., 1200.), id='reform ODC refundable with child'),
    # reform: line 12 = 2700 - 0.05 * 30000 = 1200, split 2200:500
    # between CTC and ODC; neither share is limited by tax
    pytest.param(ODC_REFUNDABLE_REFORM,
                 {'MARS': 4, 'num': 1, 'XTOT': 3, 'n24': 1,
                  'c00100': 230000., 'c05800': 40000.},
                 (1200. * 2200. / 2700., 1200. * 500. / 2700., 0.),
                 id='reform ODC refundable phase-out'),
])
def test_ChildDepTaxCredit(call_calcfunc, reform, rvars, expected):
    """
    Tests the ChildDepTaxCredit function against 2025 Schedule 8812 logic
    """
    actual = call_calcfunc('ChildDepTaxCredit', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# PersonalTaxCredit
# ----------------------------------------------------------------------


# PersonalTaxCredit computes reform-only personal credits and the
# recovery rebate credit, which was on the 2020 and 2021 Form 1040 but
# not on the 2025 Form 1040; all their parameters are zero under 2025
# current law.  The returned tuple is (personal_refundable_credit,
# personal_nonrefundable_credit, recovery_rebate_credit).
PERSONAL_CREDIT_REFORM = {
    'II_credit': {2025: [1000, 2000, 1000, 1500, 2000]},
    'II_credit_ps': {2025: [50000, 100000, 50000, 75000, 100000]},
    'II_credit_prt': {2025: 0.05},
    'II_credit_nr': {2025: [300, 600, 300, 450, 600]},
    'II_credit_nr_ps': {2025: [40000, 80000, 40000, 60000, 80000]},
    'II_credit_nr_prt': {2025: 0.01},
}
# ARPA-style recovery rebate credit applied in 2025
RRC_PERSON_REFORM = {
    'RRC_c': {2025: 1400},
    'RRC_ps': {2025: [75000, 150000, 75000, 112500, 150000]},
    'RRC_pe': {2025: [80000, 160000, 80000, 120000, 160000]},
}
# CARES-style recovery rebate credit applied in 2025
RRC_UNIT_REFORM = {
    'RRC_c_unit': {2025: [1200, 2400, 1200, 1200, 2400]},
    'RRC_c_kids': {2025: 500},
    'RRC_prt': {2025: 0.05},
    'RRC_ps': {2025: [75000, 150000, 75000, 112500, 150000]},
}


@pytest.mark.parametrize('reform, rvars, expected', [
    # 2025 current law: all three credits are zero
    pytest.param(None,
                 {'MARS': 2, 'c00100': 80000., 'XTOT': 4, 'nu18': 2},
                 (0., 0., 0.), id='current law'),
    # 2025 current law with negative AGI
    pytest.param(None,
                 {'MARS': 1, 'c00100': -5000., 'XTOT': 1},
                 (0., 0., 0.), id='current law negative AGI'),
    # reform: joint AGI below both phase-out starts
    pytest.param(PERSONAL_CREDIT_REFORM, {'MARS': 2, 'c00100': 75000.},
                 (2000., 600., 0.), id='personal credits below ps'),
    # reform: refundable 2000 - 0.05 * 20000 = 1000;
    # nonrefundable 600 - 0.01 * 40000 = 200
    pytest.param(PERSONAL_CREDIT_REFORM, {'MARS': 2, 'c00100': 120000.},
                 (1000., 200., 0.), id='personal credits phasing out'),
    # reform: refundable 2000 - 0.05 * 50000 < 0;
    # nonrefundable 600 - 0.01 * 70000 < 0
    pytest.param(PERSONAL_CREDIT_REFORM, {'MARS': 2, 'c00100': 150000.},
                 (0., 0., 0.), id='personal credits phased out'),
    # ARPA-style reform: 1400 * 1 below phase-out start
    pytest.param(RRC_PERSON_REFORM,
                 {'MARS': 1, 'c00100': 50000., 'XTOT': 1},
                 (0., 0., 1400.), id='ARPA-style below ps'),
    # ARPA-style reform: 1400 * (1 - (76000 - 75000) / 5000)
    pytest.param(RRC_PERSON_REFORM,
                 {'MARS': 1, 'c00100': 76000., 'XTOT': 1},
                 (0., 0., 1120.), id='ARPA-style phasing out'),
    # ARPA-style reform: AGI above phase-out end
    pytest.param(RRC_PERSON_REFORM,
                 {'MARS': 1, 'c00100': 90000., 'XTOT': 1},
                 (0., 0., 0.), id='ARPA-style phased out'),
    # CARES-style reform: 2400 + 2 * 500 below phase-out start
    pytest.param(RRC_UNIT_REFORM,
                 {'MARS': 2, 'c00100': 100000., 'XTOT': 4, 'nu18': 2},
                 (0., 0., 3400.), id='CARES-style below ps'),
    # CARES-style reform: 3400 - 0.05 * (160000 - 150000)
    pytest.param(RRC_UNIT_REFORM,
                 {'MARS': 2, 'c00100': 160000., 'XTOT': 4, 'nu18': 2},
                 (0., 0., 2900.), id='CARES-style phasing out'),
])
def test_PersonalTaxCredit(call_calcfunc, reform, rvars, expected):
    """
    Tests the PersonalTaxCredit function
    """
    actual = call_calcfunc('PersonalTaxCredit', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# AmOppCreditParts
# ----------------------------------------------------------------------


# AmOppCreditParts test cases follow 2025 Form 8863 Part I, whose
# amounts are hardcoded in the function: a line 2 phase-out base of
# 90000 (180000 when married filing jointly) and a line 5 phase-out
# range of 10000 (20000 when married filing jointly), which is why num
# is specified in every case.  The exact flag rounds the line 6
# fraction to three decimals.  Line 8 is 0.4 of line 7 and the Part II
# line 9 nonrefundable amount is the rest of line 7.  The reform-only
# CR_AmOppRefundable_hc and CR_AmOppNonRefundable_hc haircuts are zero
# under 2025 current law.  The returned tuple is (c10960, c87668),
# which are Form 8863 line 8 and Part II line 9.
AOTC_HAIRCUT_REFORM = {
    'CR_AmOppRefundable_hc': {2025: 0.5},
    'CR_AmOppNonRefundable_hc': {2025: 0.2},
}


@pytest.mark.parametrize('reform, rvars, expected', [
    # no tentative credit on line 1
    pytest.param(None, {'num': 1, 'c00100': 50000.},
                 (0., 0.), id='no credit'),
    # line 4 = 90000 - 50000 exceeds line 5, so line 6 = 1.000;
    # line 7 = 2500; line 8 = 0.4 * 2500; line 9 = 2500 - 1000
    pytest.param(None, {'num': 1, 'c00100': 50000., 'e87521': 2500.},
                 (1000., 1500.), id='below phase-out'),
    # line 6 = (90000 - 85000) / 10000 = 0.500; line 7 = 1250
    pytest.param(None,
                 {'num': 1, 'c00100': 85000., 'e87521': 2500., 'exact': 1},
                 (500., 750.), id='phasing out'),
    # line 6 = 3333 / 10000 rounded to 0.333; line 7 = 832.5
    pytest.param(None,
                 {'num': 1, 'c00100': 86667., 'e87521': 2500., 'exact': 1},
                 (333., 499.5), id='exact rounding'),
    # without exact rounding: line 7 = 0.3333 * 2500 = 833.25
    pytest.param(None,
                 {'num': 1, 'c00100': 86667., 'e87521': 2500., 'exact': 0},
                 (333.3, 499.95), id='no exact rounding'),
    # MAGI above the 90000 line 2 amount: line 4 = 0
    pytest.param(None, {'num': 1, 'c00100': 95000., 'e87521': 2500.},
                 (0., 0.), id='phased out'),
    # joint filers: line 6 = (180000 - 175000) / 20000 = 0.250;
    # line 7 = 0.25 * 5000 = 1250
    pytest.param(None,
                 {'num': 2, 'c00100': 175000., 'e87521': 5000., 'exact': 1},
                 (500., 750.), id='joint phasing out'),
    # reform haircuts: line 8 = 0.5 * 1000; line 9 = 0.8 * 1500
    pytest.param(AOTC_HAIRCUT_REFORM,
                 {'num': 1, 'c00100': 50000., 'e87521': 2500.},
                 (500., 1200.), id='reform haircuts'),
])
def test_AmOppCreditParts(call_calcfunc, reform, rvars, expected):
    """
    Tests the AmOppCreditParts function against 2025 Form 8863 Part I
    lines 1-8 and the Part II line 9 nonrefundable amount
    """
    actual = call_calcfunc('AmOppCreditParts', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# SchR
# ----------------------------------------------------------------------


# SchR test cases follow 2025 Schedule R Part III, whose amounts are
# hardcoded in the function: a line 10 base amount of 5000 (7500 when
# married filing jointly with both spouses 65+ and 3750 when married
# filing separately) and a line 15 AGI threshold of 7500 (10000 when
# married filing jointly and 5000 when married filing separately).
# Line 13c is nontaxable social security benefits plus nontaxable
# pensions, line 17 is half the AGI excess over line 15, line 20 is
# 0.15 of line 19, and line 21 is c05800 minus e07300 and c07180.
# The reform-only CR_SchR_hc haircut is zero under 2025 current law.
SCHR_HAIRCUT_REFORM = {'CR_SchR_hc': {2025: 0.2}}


@pytest.mark.parametrize('reform, rvars, expected', [
    # head under 65: not eligible
    pytest.param(None,
                 {'MARS': 1, 'age_head': 64, 'c00100': 5000.,
                  'c05800': 1000.},
                 0., id='under 65'),
    # Box 1: line 19 = 5000; line 20 = 0.15 * 5000
    pytest.param(None,
                 {'MARS': 1, 'age_head': 65, 'c00100': 5000.,
                  'c05800': 1000.},
                 750., id='single 65 below threshold'),
    # line 13a = 3000; line 17 = 0.5 * (9500 - 7500);
    # line 19 = 5000 - 4000; line 20 = 0.15 * 1000
    pytest.param(None,
                 {'MARS': 1, 'age_head': 65, 'c00100': 9500.,
                  'e02400': 3000., 'c05800': 1000.},
                 150., id='single 65 nontaxable OASDI and AGI excess'),
    # line 13b = 2000 - 1500; line 19 = 4500; line 20 = 0.15 * 4500
    pytest.param(None,
                 {'MARS': 1, 'age_head': 65, 'c00100': 5000.,
                  'e01500': 2000., 'e01700': 1500., 'c05800': 1000.},
                 675., id='single 65 nontaxable pensions'),
    # Box 1: line 17 = 0.5 * (20000 - 7500) exceeds line 10
    pytest.param(None,
                 {'MARS': 4, 'age_head': 70, 'c00100': 20000.,
                  'c05800': 1000.},
                 0., id='head of household 70 phased out'),
    # Box 3: line 17 = 0.5 * (12000 - 10000);
    # line 19 = 7500 - 1000; line 20 = 0.15 * 6500
    pytest.param(None,
                 {'MARS': 2, 'age_head': 66, 'age_spouse': 67,
                  'c00100': 12000., 'c05800': 2000.},
                 975., id='joint both 65+'),
    # Box 7: only spouse 65+; line 19 = 5000; line 20 = 0.15 * 5000
    pytest.param(None,
                 {'MARS': 2, 'age_head': 60, 'age_spouse': 66,
                  'c00100': 10000., 'c05800': 2000.},
                 750., id='joint spouse only 65+'),
    # Box 8: line 19 = 3750; line 20 = 0.15 * 3750
    pytest.param(None,
                 {'MARS': 3, 'age_head': 65, 'c00100': 5000.,
                  'c05800': 1000.},
                 562.5, id='separate 65'),
    # separate filer with only spouse 65+: not eligible
    pytest.param(None,
                 {'MARS': 3, 'age_head': 60, 'age_spouse': 66,
                  'c00100': 5000., 'c05800': 1000.},
                 0., id='separate spouse only 65+'),
    # line 21 = 900 - 100 - 200 is less than line 20 = 750
    pytest.param(None,
                 {'MARS': 1, 'age_head': 65, 'c00100': 5000.,
                  'c05800': 900., 'e07300': 100., 'c07180': 200.},
                 600., id='tax liability limit'),
    # reform haircut: 0.8 * 750
    pytest.param(SCHR_HAIRCUT_REFORM,
                 {'MARS': 1, 'age_head': 65, 'c00100': 5000.,
                  'c05800': 1000.},
                 600., id='reform haircut'),
])
def test_SchR(call_calcfunc, reform, rvars, expected):
    """
    Tests the SchR function against 2025 Schedule R Part III lines 10-22
    """
    actual = call_calcfunc('SchR', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# EducationTaxCredit
# ----------------------------------------------------------------------


# EducationTaxCredit test cases follow 2025 Form 8863 Part II lines 10-19
# and the Credit Limit Worksheet (CLW) in the Form 8863 instructions.
# Under 2025 current law the line 11 expense cap (LLC_Expense_c) is
# 10000 and the line 13 amount (ETC_pe_Single and ETC_pe_Married, in
# thousands) is 90000 (180000 when married filing jointly); the line 16
# phaseout spread is hardcoded as 10000 (20000 when married filing
# jointly).  CLW line 6 is c05800 minus e07300, c07180, and c07200.
# The reform-only CR_Education_hc haircut is zero under 2025 current law.
ETC_HAIRCUT_REFORM = {'CR_Education_hc': {2025: 0.2}}


@pytest.mark.parametrize('reform, rvars, expected', [
    # no lifetime learning expenses and no nonrefundable AOTC
    pytest.param(None, {'MARS': 1, 'c00100': 50000., 'c05800': 5000.},
                 0., id='no credit'),
    # line 12 = 0.2 * 5000; line 17 = 1.000
    pytest.param(None,
                 {'MARS': 1, 'c00100': 50000., 'e87530': 5000.,
                  'c05800': 5000.},
                 1000., id='below phase-out'),
    # line 11 = min(15000, 10000); line 12 = 0.2 * 10000
    pytest.param(None,
                 {'MARS': 1, 'c00100': 50000., 'e87530': 15000.,
                  'c05800': 5000.},
                 2000., id='expense cap'),
    # line 17 = (90000 - 85000) / 10000 = 0.500; line 18 = 0.5 * 1000
    pytest.param(None,
                 {'MARS': 1, 'c00100': 85000., 'e87530': 5000.,
                  'c05800': 5000., 'exact': 1},
                 500., id='phasing out'),
    # line 17 = 3333 / 10000 rounded to 0.333; line 18 = 0.333 * 1000
    pytest.param(None,
                 {'MARS': 1, 'c00100': 86667., 'e87530': 5000.,
                  'c05800': 5000., 'exact': 1},
                 333., id='exact rounding'),
    # without exact rounding: line 18 = 0.3333 * 1000
    pytest.param(None,
                 {'MARS': 1, 'c00100': 86667., 'e87530': 5000.,
                  'c05800': 5000., 'exact': 0},
                 333.3, id='no exact rounding'),
    # AGI above the 90000 line 13 amount: line 15 = 0
    pytest.param(None,
                 {'MARS': 1, 'c00100': 95000., 'e87530': 5000.,
                  'c05800': 5000.},
                 0., id='phased out'),
    # joint filers: line 17 = (180000 - 175000) / 20000 = 0.250;
    # line 18 = 0.25 * 1000
    pytest.param(None,
                 {'MARS': 2, 'c00100': 175000., 'e87530': 5000.,
                  'c05800': 5000., 'exact': 1},
                 250., id='joint phasing out'),
    # line 9 nonrefundable AOTC is not subject to the line 13-17 phaseout
    pytest.param(None,
                 {'MARS': 1, 'c00100': 95000., 'c87668': 1500.,
                  'c05800': 5000.},
                 1500., id='nonrefundable AOTC only'),
    # CLW line 3 = 1000 + 1500
    pytest.param(None,
                 {'MARS': 1, 'c00100': 50000., 'e87530': 5000.,
                  'c87668': 1500., 'c05800': 5000.},
                 2500., id='LLC and nonrefundable AOTC'),
    # CLW line 6 = 3000 - (500 + 700 + 300) is less than CLW line 3
    pytest.param(None,
                 {'MARS': 1, 'c00100': 50000., 'e87530': 5000.,
                  'c87668': 1500., 'c05800': 3000., 'e07300': 500.,
                  'c07180': 700., 'c07200': 300.},
                 1500., id='tax liability limit'),
    # CLW line 5 exceeds CLW line 4, so CLW line 6 = 0
    pytest.param(None,
                 {'MARS': 1, 'c00100': 50000., 'e87530': 5000.,
                  'c87668': 1500., 'c05800': 1000., 'e07300': 1500.},
                 0., id='no tax liability'),
    # reform haircut: 0.8 * 2500
    pytest.param(ETC_HAIRCUT_REFORM,
                 {'MARS': 1, 'c00100': 50000., 'e87530': 5000.,
                  'c87668': 1500., 'c05800': 5000.},
                 2000., id='reform haircut'),
])
def test_EducationTaxCredit(call_calcfunc, reform, rvars, expected):
    """
    Tests the EducationTaxCredit function against 2025 Form 8863 Part II
    lines 10-19 and the Form 8863 instructions Credit Limit Worksheet
    """
    actual = call_calcfunc('EducationTaxCredit', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# CharityCredit
# ----------------------------------------------------------------------


# CharityCredit is a reform-only nonrefundable credit for charitable
# giving with no 2025 IRS form; its parameters are zero under 2025
# current law.  The credit is CR_Charity_rt times the giving in excess
# of the larger of the MARS-indexed CR_Charity_f dollar floor and the
# CR_Charity_frt share of AGI.
CHARITY_RATE_REFORM = {'CR_Charity_rt': {2025: 0.25}}
CHARITY_FLOOR_REFORM = {
    'CR_Charity_rt': {2025: 0.25},
    'CR_Charity_f': {2025: [500, 1000, 500, 500, 1000]},
    'CR_Charity_frt': {2025: 0.02},
}


@pytest.mark.parametrize('reform, rvars, expected', [
    # 2025 current law: no charity credit
    pytest.param(None,
                 {'MARS': 1, 'e19800': 3000., 'c00100': 50000.},
                 0., id='current law'),
    # rate-only reform: 0.25 * (1500 + 500) with no floor
    pytest.param(CHARITY_RATE_REFORM,
                 {'MARS': 1, 'e19800': 1500., 'e20100': 500.,
                  'c00100': 50000.},
                 500., id='reform no floor'),
    # floor reform: no giving
    pytest.param(CHARITY_FLOOR_REFORM,
                 {'MARS': 1, 'c00100': 50000.},
                 0., id='reform no giving'),
    # floor = max(0.02 * 20000, 500) = 500; 0.25 * (3000 - 500)
    pytest.param(CHARITY_FLOOR_REFORM,
                 {'MARS': 1, 'e19800': 3000., 'c00100': 20000.},
                 625., id='reform dollar floor binds'),
    # floor = max(0.02 * 20000, 1000) = 1000; 0.25 * (3000 - 1000)
    pytest.param(CHARITY_FLOOR_REFORM,
                 {'MARS': 2, 'e19800': 3000., 'c00100': 20000.},
                 500., id='reform joint dollar floor binds'),
    # floor = max(0.02 * 100000, 500) = 2000; 0.25 * (3000 + 1000 - 2000)
    pytest.param(CHARITY_FLOOR_REFORM,
                 {'MARS': 1, 'e19800': 3000., 'e20100': 1000.,
                  'c00100': 100000.},
                 500., id='reform AGI floor binds'),
    # floor = 2000 exceeds giving of 1500
    pytest.param(CHARITY_FLOOR_REFORM,
                 {'MARS': 1, 'e19800': 1500., 'c00100': 100000.},
                 0., id='reform giving below floor'),
])
def test_CharityCredit(call_calcfunc, reform, rvars, expected):
    """
    Tests the reform-only CharityCredit function
    """
    actual = call_calcfunc('CharityCredit', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# NonrefundableCredits
# ----------------------------------------------------------------------


# NonrefundableCredits test cases follow the 2025 Schedule 3 Part I line
# order plus Form 1040 line 19, limiting each credit in turn against the
# Form 1040 line 18 tax (c05800) that remains after the credits ahead of
# it: Sch 3 lines 1-4 (foreign tax, child and dependent care, education,
# retirement savings), then Form 1040 line 19 (CTC, then ODC), then Sch 3
# lines 5a, 6a, 6b, 6d, and 6z (residential energy, general business,
# prior-year minimum tax, Sch R, other).  The reform-only charity and
# personal nonrefundable credits, which are computed upstream and are
# zero under current law, come last.  The reform-only CR_*_hc haircuts
# are zero and the CTC_is_refundable and ODC_is_refundable switches are
# false under 2025 current law.  The returned tuple is (c07180, c07200,
# c07220, c07230, c07240, odc, c07260, c07300, c07400, c07600, c08000,
# charity_credit, personal_nonrefundable_credit).
NRC_CREDITS = {
    'e07300': 600., 'c07180': 1000., 'c07230': 500., 'e07240': 300.,
    'c07220': 2200., 'odc': 500., 'e07260': 400., 'e07400': 700.,
    'e07600': 200., 'c07200': 800., 'p08000': 100.,
}
NRC_HAIRCUT_REFORM = {
    'CR_ForeignTax_hc': {2025: 0.5},
    'CR_RetirementSavings_hc': {2025: 0.5},
    'CR_ResidentialEnergy_hc': {2025: 0.5},
    'CR_GeneralBusiness_hc': {2025: 0.5},
    'CR_MinimumTax_hc': {2025: 0.5},
    'CR_OtherCredits_hc': {2025: 0.5},
}
NRC_CTC_REFUNDABLE_REFORM = {'CTC_is_refundable': {2025: True}}
NRC_ODC_REFUNDABLE_REFORM = {'ODC_is_refundable': {2025: True}}


@pytest.mark.parametrize('reform, rvars, expected', [
    # line 18 tax of 20000 exceeds the 7300 sum of all credits
    pytest.param(None, {**NRC_CREDITS, 'c05800': 20000.},
                 (1000., 800., 2200., 500., 300., 500.,
                  400., 600., 700., 200., 100., 0., 0.),
                 id='no tax limit'),
    # no tax liability: every credit is limited to zero
    pytest.param(None, {**NRC_CREDITS, 'c05800': 0.},
                 (0., 0., 0., 0., 0., 0.,
                  0., 0., 0., 0., 0., 0., 0.),
                 id='no tax'),
    # negative tax is treated as zero tax
    pytest.param(None, {**NRC_CREDITS, 'c05800': -1000.},
                 (0., 0., 0., 0., 0., 0.,
                  0., 0., 0., 0., 0., 0., 0.),
                 id='negative tax'),
    # 2000 - 600 (line 1) - 1000 (line 2) = 400 left for line 3
    pytest.param(None, {**NRC_CREDITS, 'c05800': 2000.},
                 (1000., 0., 0., 400., 0., 0.,
                  0., 600., 0., 0., 0., 0., 0.),
                 id='limited in Sch 3 line 3'),
    # 4000 - (600 + 1000 + 500 + 300) = 1600 left for CTC
    pytest.param(None, {**NRC_CREDITS, 'c05800': 4000.},
                 (1000., 0., 1600., 500., 300., 0.,
                  0., 600., 0., 0., 0., 0., 0.),
                 id='limited in CTC'),
    # 6500 - 2400 (lines 1-4) - 2700 (line 19) - (400 + 700 + 200)
    # = 100 left for Sch 3 line 6d; nothing left for line 6z
    pytest.param(None, {**NRC_CREDITS, 'c05800': 6500.},
                 (1000., 100., 2200., 500., 300., 500.,
                  400., 600., 700., 200., 0., 0., 0.),
                 id='limited in Sch 3 line 6d'),
    # a negative credit is treated as zero and does not raise the
    # tax available to later credits
    pytest.param(None,
                 {'c05800': 1000., 'e07300': -500., 'c07180': 1200.},
                 (1000., 0., 0., 0., 0., 0.,
                  0., 0., 0., 0., 0., 0., 0.),
                 id='negative credit'),
    # upstream reform-only credits: 1500 - 1000 (line 2) - 300 (charity)
    # = 200 left for the personal nonrefundable credit
    pytest.param(None,
                 {'c05800': 1500., 'c07180': 1000., 'charity_credit': 300.,
                  'personal_nonrefundable_credit': 400.},
                 (1000., 0., 0., 0., 0., 0.,
                  0., 0., 0., 0., 0., 300., 200.),
                 id='reform-only credits limited'),
    # reform haircuts: half of each raw-input credit is allowed
    pytest.param(NRC_HAIRCUT_REFORM, {**NRC_CREDITS, 'c05800': 20000.},
                 (1000., 800., 2200., 500., 150., 500.,
                  200., 300., 350., 100., 50., 0., 0.),
                 id='reform haircuts'),
    # reform refundable CTC is not limited: 4000 - 2400 (lines 1-4)
    # - 500 (ODC) - 400 (line 5a) = 700 left for line 6a
    pytest.param(NRC_CTC_REFUNDABLE_REFORM,
                 {**NRC_CREDITS, 'c05800': 4000.},
                 (1000., 0., 2200., 500., 300., 500.,
                  400., 600., 700., 0., 0., 0., 0.),
                 id='reform refundable CTC'),
    # reform refundable ODC is not limited: 4000 - 2400 (lines 1-4)
    # = 1600 left for CTC; nothing left for later credits
    pytest.param(NRC_ODC_REFUNDABLE_REFORM,
                 {**NRC_CREDITS, 'c05800': 4000.},
                 (1000., 0., 1600., 500., 300., 500.,
                  0., 600., 0., 0., 0., 0., 0.),
                 id='reform refundable ODC'),
])
def test_NonrefundableCredits(call_calcfunc, reform, rvars, expected):
    """
    Tests the NonrefundableCredits function against the 2025 Schedule 3
    Part I and Form 1040 line 19 credit ordering
    """
    actual = call_calcfunc('NonrefundableCredits', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


def test_NonrefundableCredits_2021(call_calcfunc):
    """
    Tests that under 2021 current law (ARPA) the CTC is refundable and so
    is not limited, while the ODC is nonrefundable and so is limited by
    the 300 of tax liability (2021 Sch 8812 lines 14c-14d)
    """
    actual = call_calcfunc('NonrefundableCredits', year=2021,
                           c05800=300., c07220=3000., odc=500.)
    expected = (0., 0., 3000., 0., 0., 300.,
                0., 0., 0., 0., 0., 0., 0.)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# AdditionalCTC
# ----------------------------------------------------------------------


# AdditionalCTC test cases use the 2025 current-law values, which match
# the 2025 Schedule 8812 Part II: a refundable amount of up to 1700 per
# qualifying child (line 16b), a rate of 0.15 applied to earned income
# above 2500 (lines 18a-20), and the Part II-B payroll-tax alternative
# for filing units with three or more qualifying children (lines 21-26).
# The codtc_limited argument is the Part I credit not absorbed by tax
# (line 16a).  The credit_claim_urn is zero unless specified, which
# implies the credit is always claimed.  The ACTC_rt_bonus_under6family
# rate is zero and the CTC_is_refundable and CTC_include17 switches are
# false under 2025 current law.
ACTC_TWO_KIDS = {'MARS': 2, 'n24': 2, 'codtc_limited': 4400.}
ACTC_THREE_KIDS = {'MARS': 2, 'n24': 3, 'codtc_limited': 6600.,
                   'earned': 10000.}
ACTC_REFUNDABLE_REFORM = {'CTC_is_refundable': {2025: True}}
ACTC_INCLUDE17_REFORM = {'CTC_include17': {2025: True}}
ACTC_UNDER6_BONUS_REFORM = {'ACTC_rt_bonus_under6family': {2025: 0.1}}


@pytest.mark.parametrize('reform, rvars, expected', [
    # no line 16a amount left over from Part I
    pytest.param(None, {**ACTC_TWO_KIDS, 'codtc_limited': 0.,
                        'earned': 50000.}, 0.,
                 id='no leftover credit'),
    # line 16b = 2 * 1700 = 3400; line 20 = 0.15 * (50000 - 2500)
    # = 7125; line 27 = min(line 17 = 3400, 7125)
    pytest.param(None, {**ACTC_TWO_KIDS, 'earned': 50000.}, 3400.,
                 id='limited by line 16b'),
    # line 17 = min(1000, 3400) = 1000
    pytest.param(None, {**ACTC_TWO_KIDS, 'codtc_limited': 1000.,
                        'earned': 50000.}, 1000.,
                 id='limited by line 16a'),
    # line 20 = 0.15 * (10000 - 2500) = 1125
    pytest.param(None, {**ACTC_TWO_KIDS, 'earned': 10000.}, 1125.,
                 id='limited by earned income'),
    # earned income below the 2500 threshold: line 20 = 0
    pytest.param(None, {**ACTC_TWO_KIDS, 'earned': 2000.}, 0.,
                 id='earned income below threshold'),
    # three children: line 20 = 0.15 * (50000 - 2500) = 7125 exceeds
    # line 17 = min(6600, 3 * 1700) = 5100
    pytest.param(None, {**ACTC_THREE_KIDS, 'earned': 50000.}, 5100.,
                 id='three children limited by line 17'),
    # three children with no payroll tax: line 27 = max(line 20, 0)
    pytest.param(None, ACTC_THREE_KIDS, 1125.,
                 id='three children no payroll tax'),
    # three children: line 24 = 0.5 * 3000 + 500 + 100 = 2100;
    # line 26 = 2100 - (200 + 100) = 1800 exceeds line 20 = 1125
    pytest.param(None, {**ACTC_THREE_KIDS, 'ptax_was': 3000.,
                        'c03260': 500., 'e09800': 100., 'c59660': 200.,
                        'e11200': 100.}, 1800.,
                 id='three children payroll tax'),
    # three children: EITC of 3000 exceeds line 24 = 2100, so line 26
    # = 0 and line 27 = line 20 = 1125
    pytest.param(None, {**ACTC_THREE_KIDS, 'ptax_was': 3000.,
                        'c03260': 500., 'e09800': 100., 'c59660': 3000.},
                 1125., id='three children EITC exceeds payroll tax'),
    # claim probability = 1.1 * 1125 / 3400 = 0.364 exceeds urn
    pytest.param(None, {**ACTC_TWO_KIDS, 'earned': 10000.,
                        'credit_claim_urn': 0.3}, 1125.,
                 id='credit claimed'),
    # claim probability = 1.1 * 1125 / 3400 = 0.364 below urn
    pytest.param(None, {**ACTC_TWO_KIDS, 'earned': 10000.,
                        'credit_claim_urn': 0.5}, 0.,
                 id='credit not claimed'),
    # reform refundable CTC is handled in Part I: line 16b = 0
    pytest.param(ACTC_REFUNDABLE_REFORM,
                 {**ACTC_TWO_KIDS, 'earned': 50000.}, 0.,
                 id='reform refundable CTC'),
    # a 17-year-old is not a qualifying child: line 16b = 1 * 1700
    pytest.param(None, {'MARS': 1, 'n24': 1, 'nu18': 2, 'age_head': 40,
                        'codtc_limited': 4400., 'earned': 50000.},
                 1700., id='child age 17'),
    # reform counts a 17-year-old as a qualifying child: 2 * 1700
    pytest.param(ACTC_INCLUDE17_REFORM,
                 {'MARS': 1, 'n24': 1, 'nu18': 2, 'age_head': 40,
                  'codtc_limited': 4400., 'earned': 50000.},
                 3400., id='reform include age 17'),
    # reform under-6 bonus: (0.15 + 0.1) * (10000 - 2500)
    pytest.param(ACTC_UNDER6_BONUS_REFORM,
                 {**ACTC_TWO_KIDS, 'nu06': 1, 'earned': 10000.}, 1875.,
                 id='reform under-6 bonus rate'),
])
def test_AdditionalCTC(call_calcfunc, reform, rvars, expected):
    """
    Tests the AdditionalCTC function against 2025 Schedule 8812 Part II
    logic
    """
    actual = call_calcfunc('AdditionalCTC', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# C1040
# ----------------------------------------------------------------------


# C1040 test cases follow 2025 Form 1040 lines 21-24: line 21 (c07100)
# is the sum of the limited nonrefundable credits (Sch 3 line 8 plus the
# Form 1040 line 19 CTC and ODC), line 22 is max(0, line 18 (c05800) -
# line 21), line 23 (othertaxes) is the sum of the modeled Schedule 2
# Part II other taxes (lines 4, 7, 8, 11, 12, and 18), and line 24
# (c09200) is line 22 + line 23.  The reform-only charity and personal
# nonrefundable credits are zero, and the CTC_is_refundable and
# ODC_is_refundable switches are false, under 2025 current law.  The
# returned tuple is (c07100, othertaxes, c09200).
C1040_CREDITS = {
    'c07300': 600., 'c07180': 1000., 'c07230': 500., 'c07240': 300.,
    'c07220': 2200., 'odc': 500., 'c07260': 400., 'c07400': 700.,
    'c07600': 200., 'c07200': 800., 'c08000': 100.,
}
C1040_OTHER_TAXES = {
    'setax': 1500., 'e09800': 100., 'e09900': 200., 'ptax_amc': 300.,
    'niit': 400., 'e09700': 50.,
}
C1040_CTC_REFUNDABLE_REFORM = {'CTC_is_refundable': {2025: True}}
C1040_ODC_REFUNDABLE_REFORM = {'ODC_is_refundable': {2025: True}}


@pytest.mark.parametrize('reform, rvars, expected', [
    # no credits and no other taxes: line 24 = line 18
    pytest.param(None, {'c05800': 10000.}, (0., 0., 10000.),
                 id='no credits or other taxes'),
    # line 21 = 7300; line 24 = 20000 - 7300
    pytest.param(None, {**C1040_CREDITS, 'c05800': 20000.},
                 (7300., 0., 12700.),
                 id='credits only'),
    # line 21 = 7300 exceeds line 18 = 5000, so line 22 = 0
    pytest.param(None, {**C1040_CREDITS, 'c05800': 5000.},
                 (7300., 0., 0.),
                 id='credits exceed tax'),
    # line 23 = 50 + 100 + 200 + 400 + 1500 + 300 = 2550
    pytest.param(None, C1040_OTHER_TAXES, (0., 2550., 2550.),
                 id='other taxes only'),
    # line 24 = (20000 - 7300) + 2550
    pytest.param(None,
                 {**C1040_CREDITS, **C1040_OTHER_TAXES, 'c05800': 20000.},
                 (7300., 2550., 15250.),
                 id='credits and other taxes'),
    # line 22 = 0 when credits exceed tax, but line 23 is still owed
    pytest.param(None,
                 {**C1040_CREDITS, **C1040_OTHER_TAXES, 'c05800': 5000.},
                 (7300., 2550., 2550.),
                 id='credits exceed tax with other taxes'),
    # upstream reform-only credits: line 21 = 300 + 200 = 500
    pytest.param(None,
                 {'c05800': 1000., 'charity_credit': 300.,
                  'personal_nonrefundable_credit': 200.},
                 (500., 0., 500.),
                 id='reform-only credits'),
    # reform refundable CTC is excluded: line 21 = 7300 - 2200 = 5100
    pytest.param(C1040_CTC_REFUNDABLE_REFORM,
                 {**C1040_CREDITS, 'c05800': 20000.},
                 (5100., 0., 14900.),
                 id='reform refundable CTC'),
    # reform refundable ODC is excluded: line 21 = 7300 - 500 = 6800
    pytest.param(C1040_ODC_REFUNDABLE_REFORM,
                 {**C1040_CREDITS, 'c05800': 20000.},
                 (6800., 0., 13200.),
                 id='reform refundable ODC'),
])
def test_C1040(call_calcfunc, reform, rvars, expected):
    """
    Tests the C1040 function against 2025 Form 1040 lines 21-24 and
    Schedule 2 Part II logic
    """
    actual = call_calcfunc('C1040', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# CTC_new
# ----------------------------------------------------------------------


# CTC_new is a reform-only refundable child credit (like the 2021 ARPA
# credit) with no 2025 IRS form; its parameters are zero under 2025
# current law.
CTC_NEW_REFORM = {
    'CTC_new_c': {2025: 1000},
    'CTC_new_c_under6_bonus': {2025: 600},
    'CTC_new_ps': {2025: [75000, 150000, 75000, 112500, 150000]},
    'CTC_new_prt': {2025: 0.05},
    'CTC_new_for_all': {2025: True},
}
CTC_NEW_PHASEIN_REFORM = {
    'CTC_new_c': {2025: 1000},
    'CTC_new_rt': {2025: 0.15},
    'CTC_new_ps': {2025: [75000, 150000, 75000, 112500, 150000]},
    'CTC_new_prt': {2025: 0.05},
}
CTC_NEW_REFUND_LIMIT_REFORM = {
    **CTC_NEW_REFORM,
    'CTC_new_refund_limited': {2025: True},
    'CTC_new_refund_limit_payroll_rt': {2025: 1.0},
}
CTC_NEW_ALL_PAYROLL_REFORM = {
    **CTC_NEW_REFUND_LIMIT_REFORM,
    'CTC_new_refund_limited_all_payroll': {2025: True},
}
CTC_NEW_INCLUDE17_REFORM = {**CTC_NEW_REFORM, 'CTC_include17': {2025: True}}


@pytest.mark.parametrize('reform, rvars, expected', [
    # 2025 current law: no new CTC
    pytest.param(None,
                 {'MARS': 4, 'n24': 2, 'nu06': 1, 'c00100': 50000.}, 0.,
                 id='current law'),
    # reform: 2 * 1000 + 1 * 600
    pytest.param(CTC_NEW_REFORM,
                 {'MARS': 4, 'n24': 2, 'nu06': 1, 'c00100': 50000.}, 2600.,
                 id='reform'),
    # reform: 2600 - 0.05 * (120000 - 112500)
    pytest.param(CTC_NEW_REFORM,
                 {'MARS': 4, 'n24': 2, 'nu06': 1, 'c00100': 120000.},
                 2225., id='reform phase-out smoothed'),
    # reform: excess 7500 rounded up to 8000: 2600 - 0.05 * 8000
    pytest.param(CTC_NEW_REFORM,
                 {'MARS': 4, 'n24': 2, 'nu06': 1, 'c00100': 120000.,
                  'exact': 1},
                 2200., id='reform phase-out exact'),
    # reform: no qualifying children
    pytest.param(CTC_NEW_REFORM,
                 {'MARS': 4, 'nu18': 1, 'c00100': 50000.}, 0.,
                 id='reform no children'),
    # phase-in reform: min(0.15 * 5000, 1000)
    pytest.param(CTC_NEW_PHASEIN_REFORM,
                 {'MARS': 1, 'n24': 1, 'c00100': 5000.}, 750.,
                 id='reform phase-in'),
    # refund-limit reform: refund = 2600 - 500 = 2100; limit =
    # 1.0 * 1000 OASDI tax; credit = 2600 - (2100 - 1000)
    pytest.param(CTC_NEW_REFUND_LIMIT_REFORM,
                 {'MARS': 4, 'n24': 2, 'nu06': 1, 'c00100': 50000.,
                  'c09200': 500., 'ptax_oasdi': 1000.},
                 1500., id='reform refund limit'),
    # all-payroll refund-limit reform: refund = 2600 - 500 = 2100;
    # limit = 1.0 * 1600 total payroll tax; credit = 2600 - (2100 - 1600)
    pytest.param(CTC_NEW_ALL_PAYROLL_REFORM,
                 {'MARS': 4, 'n24': 2, 'nu06': 1, 'c00100': 50000.,
                  'c09200': 500., 'ptax_oasdi': 1000., 'payrolltax': 1600.},
                 2100., id='reform refund limit all payroll'),
    # reform including a 17-year-old as a qualifying child: 1 * 1000
    # (compare the reform no children case above)
    pytest.param(CTC_NEW_INCLUDE17_REFORM,
                 {'MARS': 4, 'nu18': 1, 'age_head': 40, 'c00100': 50000.},
                 1000., id='reform include age 17'),
    # reform without a CTC_new phase-out: 1000 is not reduced above
    # CTC_ps, where the CTC_ps phase-out exceeds the 2200 tentative CTC
    pytest.param({'CTC_new_c': {2025: 1000},
                  'CTC_new_for_all': {2025: True}},
                 {'MARS': 1, 'n24': 1, 'c00100': 500000.},
                 1000., id='reform no phase-out'),
])
def test_CTC_new(call_calcfunc, reform, rvars, expected):
    """
    Tests the CTC_new function
    """
    actual = call_calcfunc('CTC_new', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# Under 2021 current law (ARPA), the CTC_new increase is 1600 per child
# under 6.  Its phase-out above CTC_new_ps is capped by IRC section
# 24(i)(4)(B) at 0.05 * (CTC_ps - CTC_new_ps), which is 4375 for a
# head of household, and above CTC_ps the 0.05 * excess reduction of
# the combined credit first reduces the tentative CTC and ODC (line 8)
# and only then ctc_new.  Each case has three children under 6, so the
# increase is 4800 and the tentative CTC is 6000.
HOH3 = {'MARS': 4, 'n24': 3, 'nu18': 3, 'nu06': 3, 'age_head': 40,
        'num': 1, 'XTOT': 4}


@pytest.mark.parametrize('rvars, expected', [
    # 4800 - 0.05 * (150000 - 112500), which is below the cap
    pytest.param({**HOH3, 'c00100': 150000.}, 2925., id='below cap'),
    # 4800 - 4375 cap
    pytest.param({**HOH3, 'c00100': 210000.}, 425., id='at cap'),
    # 0.05 * (325000 - 200000) = 6250, of which 250 exceeds the 6000
    # tentative CTC: 425 - 250
    pytest.param({**HOH3, 'c00100': 325000.}, 175., id='above CTC_ps'),
    # excess 125500 rounded up to 126000: 0.05 * 126000 = 6300, of
    # which 300 exceeds the 6000 tentative CTC: 425 - 300
    pytest.param({**HOH3, 'c00100': 325500., 'exact': 1}, 125.,
                 id='above CTC_ps exact'),
    # 0.05 * 140000 = 7000 exceeds 6000 + 425
    pytest.param({**HOH3, 'c00100': 340000.}, 0., id='fully phased out'),
    # one other dependent adds 500 ODC to line 8, so the 6250
    # reduction leaves 250 of the 6500 tentative CTC and ODC; the ODC has
    # first claim on the credit, so its other 250 comes out of ctc_new:
    # 425 - 250
    pytest.param({**HOH3, 'XTOT': 5, 'c00100': 325000.}, 175.,
                 id='above CTC_ps with ODC'),
    # joint: 8 * 1600 = 12800 increase capped at 0.05 * 250000 = 12500
    pytest.param({'MARS': 2, 'n24': 8, 'nu18': 8, 'nu06': 8,
                  'age_head': 40, 'age_spouse': 40, 'num': 2, 'XTOT': 10,
                  'c00100': 420000.},
                 300., id='joint at cap'),
])
def test_CTC_new_2021(call_calcfunc, rvars, expected):
    """
    Tests the CTC_new function under 2021 current law
    """
    actual = call_calcfunc('CTC_new', year=2021, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# The 2021 Schedule 8812 gives the ODC first claim on the whole line 12
# credit, including the ARPA increase: line 14a = min(line 7, line 12) and
# line 14b = line 12 - line 14a.  Each case is a head of household with
# three children under 6, so line 5 = 6000 + 425 above CTC_ps, and with
# other dependents.  Expected values are lines 14a and 14b.
@pytest.mark.parametrize('others, agi, line14a, line14b', [
    # line 12 = 6425 + 500 - 0.05 * 100000 = 1925
    pytest.param(1, 300000., 500., 1425., id='ODC in pre-ARPA credit'),
    # line 12 = 6925 - 0.05 * 125000 = 675
    pytest.param(1, 325000., 500., 175., id='ODC partly in ARPA increase'),
    # line 12 = 6925 - 0.05 * 130000 = 425, which is less than line 7
    pytest.param(1, 330000., 425., 0., id='ODC takes all'),
    # line 12 = 7425 - 0.05 * 145000 = 175
    pytest.param(2, 345000., 175., 0., id='pre-ARPA credit gone'),
    # line 12 = 6925 - 0.05 * 140000 < 0
    pytest.param(1, 340000., 0., 0., id='fully phased out'),
])
def test_CTC_ODC_split_2021(call_calcfunc, others, agi, line14a, line14b):
    """
    Tests the ODC and refundable CTC split under 2021 current law
    """
    rvars = {**HOH3, 'XTOT': 4 + others, 'c00100': agi}
    c07220, odc, codtc_limited = call_calcfunc(
        'ChildDepTaxCredit', year=2021, c05800=70000., **rvars)
    ctc_new = call_calcfunc('CTC_new', year=2021, **rvars)
    actual = (odc, c07220 + ctc_new, codtc_limited)
    expected = (line14a, line14b, 0.)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# IITAX
# ----------------------------------------------------------------------


# IITAX test cases follow 2025 Form 1040 lines 24-32: refund is the
# line 32 sum of refundable credits (line 27a EIC c59660, line 28 ACTC
# c11070, line 29 AOC c10960, line 30 RRC, and line 31 refundable CDCC
# plus reform-only credits), and iitax is line 24 (c09200) minus line
# 32.  Under 2025 current law, the CTC_is_refundable, ODC_is_refundable,
# and soi_iitax switches are all false, so setax, e09800, and ptax_amc
# are shifted from iitax to payrolltax.  The returned tuple is (eitc,
# refund, ctc_total, ctc_refundable, ctc_nonrefundable, iitax,
# payrolltax, combined).
IITAX_CREDITS = {
    'c59660': 3000., 'c11070': 1200., 'c10960': 800., 'CDCC_refund': 500.,
    'c07220': 2000., 'odc': 500.,
}
IITAX_REFORM_CREDITS = {
    'personal_refundable_credit': 400., 'ctc_new': 1000.,
    'recovery_rebate_credit': 300.,
}
IITAX_SHIFTED_TAXES = {'setax': 1500., 'e09800': 100., 'ptax_amc': 300.}
IITAX_SOI_REFORM = {'soi_iitax': {2025: True}}
IITAX_CTC_REFUNDABLE_REFORM = {'CTC_is_refundable': {2025: True}}
IITAX_ODC_REFUNDABLE_REFORM = {'ODC_is_refundable': {2025: True}}
IITAX_BOTH_REFUNDABLE_REFORM = {
    **IITAX_CTC_REFUNDABLE_REFORM, **IITAX_ODC_REFUNDABLE_REFORM,
}


@pytest.mark.parametrize('reform, rvars, expected', [
    # no credits: iitax = line 24
    pytest.param(None, {'c09200': 10000., 'payrolltax': 5000.},
                 (0., 0., 0., 0., 0., 10000., 5000., 15000.),
                 id='no credits'),
    # refund = 3000 + 1200 + 800 + 500 = 5500; ctc_total = 2000 + 1200
    # + 500 = 3700 with only the 1200 ACTC refundable; iitax = 10000 -
    # 5500
    pytest.param(None,
                 {**IITAX_CREDITS, 'c09200': 10000., 'payrolltax': 5000.},
                 (3000., 5500., 3700., 1200., 2500., 4500., 5000., 9500.),
                 id='refundable credits'),
    # refund exceeds line 24, so iitax is negative
    pytest.param(None,
                 {**IITAX_CREDITS, 'c09200': 2000., 'payrolltax': 5000.},
                 (3000., 5500., 3700., 1200., 2500., -3500., 5000., 1500.),
                 id='refund exceeds tax'),
    # reform-only credits: refund = 400 + 1000 + 300 = 1700; the new
    # CTC is refundable
    pytest.param(None, {**IITAX_REFORM_CREDITS, 'c09200': 10000.},
                 (0., 1700., 1000., 1000., 0., 8300., 0., 8300.),
                 id='reform-only credits'),
    # current-law soi_iitax=false: 1500 + 100 + 300 = 1900 shifted from
    # iitax to payrolltax; combined is unchanged
    pytest.param(None,
                 {**IITAX_SHIFTED_TAXES, 'c09200': 10000.,
                  'payrolltax': 5000.},
                 (0., 0., 0., 0., 0., 8100., 6900., 15000.),
                 id='tax-analysis concept'),
    # reform soi_iitax=true: nothing shifted
    pytest.param(IITAX_SOI_REFORM,
                 {**IITAX_SHIFTED_TAXES, 'c09200': 10000.,
                  'payrolltax': 5000.},
                 (0., 0., 0., 0., 0., 10000., 5000., 15000.),
                 id='reform SOI concept'),
    # reform refundable CTC: refund = 5500 + 2000; ctc_refundable =
    # 2000 + 1200
    pytest.param(IITAX_CTC_REFUNDABLE_REFORM,
                 {**IITAX_CREDITS, 'c09200': 10000., 'payrolltax': 5000.},
                 (3000., 7500., 3700., 3200., 500., 2500., 5000., 7500.),
                 id='reform refundable CTC'),
    # reform refundable ODC: refund = 5500 + 500; ctc_refundable =
    # 1200 + 500
    pytest.param(IITAX_ODC_REFUNDABLE_REFORM,
                 {**IITAX_CREDITS, 'c09200': 10000., 'payrolltax': 5000.},
                 (3000., 6000., 3700., 1700., 2000., 4000., 5000., 9000.),
                 id='reform refundable ODC'),
    # reform refundable CTC and ODC: all of ctc_total is refundable
    pytest.param(IITAX_BOTH_REFUNDABLE_REFORM,
                 {**IITAX_CREDITS, 'c09200': 10000., 'payrolltax': 5000.},
                 (3000., 8000., 3700., 3700., 0., 2000., 5000., 7000.),
                 id='reform refundable CTC and ODC'),
])
def test_IITAX(call_calcfunc, reform, rvars, expected):
    """
    Tests the IITAX function against 2025 Form 1040 lines 24-32 logic
    """
    actual = call_calcfunc('IITAX', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# LumpSumTax
# ----------------------------------------------------------------------


# LumpSumTax is a reform-only construct with no IRS form; LST is zero
# under 2025 current law.  The returned tuple is (lumpsum_tax, combined).
LST_REFORM = {'LST': {2025: 200}}


@pytest.mark.parametrize('reform, rvars, expected', [
    # 2025 current law: no lump-sum tax and combined is unchanged
    pytest.param(None, {'num': 2, 'XTOT': 4, 'combined': 1000.},
                 (0., 1000.), id='current law'),
    # reform: 200 * max(2, 4) = 800 added to combined
    pytest.param(LST_REFORM, {'num': 2, 'XTOT': 4, 'combined': 1000.},
                 (800., 1800.), id='reform family'),
    # reform: 200 * max(1, 0) = 200
    pytest.param(LST_REFORM, {'num': 1, 'XTOT': 0, 'combined': 1000.},
                 (200., 1200.), id='reform no exemptions'),
    # reform: dependent filers are exempt
    pytest.param(LST_REFORM,
                 {'DSI': 1, 'num': 1, 'XTOT': 1, 'combined': 1000.},
                 (0., 1000.), id='reform dependent'),
])
def test_LumpSumTax(call_calcfunc, reform, rvars, expected):
    """
    Tests the LumpSumTax function
    """
    actual = call_calcfunc('LumpSumTax', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# ExpandIncome
# ----------------------------------------------------------------------


# ExpandIncome and AfterTaxIncome are model-only accounting constructs
# with no IRS form.


def test_ExpandIncome(call_calcfunc):
    """
    Tests the ExpandIncome function, which sums its income arguments
    """
    rvars = {
        'e00200': 50000., 'pencon_p': 3000., 'pencon_s': 2000.,
        'e00300': 1000., 'e00400': 500., 'e00600': 2000.,
        'e00700': 100., 'e00800': 0., 'e00900': 10000., 'e01100': 50.,
        'e01200': -200., 'e01400': 4000., 'e01500': 6000.,
        'e02000': 7000., 'e02100': -1000.,
        'p22250': -2000., 'p23250': 5000., 'cmbtp': 300.,
        'ptax_er_p': 3825., 'ptax_er_s': 0., 'benefit_value_total': 1200.,
    }
    # wages: 50000 + 3000 + 2000 = 55000
    # investment income: 1000 + 500 + 2000 = 3500
    # other income: 100 + 0 + 10000 + 50 - 200 + 4000 + 6000
    #               + 7000 - 1000 = 25950
    # capital gains: -2000 + 5000 = 3000
    # other: 300 + 3825 + 0 + 1200 = 5325
    expected = 55000. + 3500. + 25950. + 3000. + 5325.
    assert np.allclose(expected, 92775.)
    actual = call_calcfunc('ExpandIncome', **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# AfterTaxIncome
# ----------------------------------------------------------------------


@pytest.mark.parametrize('rvars, expected', [
    # 100000 - 25000
    pytest.param({'expanded_income': 100000., 'combined': 25000.}, 75000.,
                 id='positive tax'),
    # a net refund (negative combined tax) raises after-tax income
    pytest.param({'expanded_income': 100000., 'combined': -3000.},
                 103000., id='negative tax'),
])
def test_AfterTaxIncome(call_calcfunc, rvars, expected):
    """
    Tests the AfterTaxIncome function
    """
    actual = call_calcfunc('AfterTaxIncome', **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# ----------------------------------------------------------------------
# dc_ee_pencon_taxable reform
# ----------------------------------------------------------------------


# Under current law, employee elective-deferral contributions to DC
# pension plans (pencon_p and pencon_s) are excluded from W-2 box 1
# wages (e00200), and so are excluded from Form 1040 line 1 wages and
# from earned income, but they are included in W-2 box 5 Medicare wages
# and W-2 box 3 social security wages.  The dc_ee_pencon_taxable reform
# includes them in Form 1040 line 1 wages and in earned income, while
# leaving FICA payroll taxes unchanged.
PENCON_TAXABLE_REFORM = {'dc_ee_pencon_taxable': {2025: True}}
PENCON_AGIINC_ITEMS = {
    'MARS': 2, 'e00200': 72000., 'pencon_p': 5000., 'pencon_s': 3000.,
}


@pytest.mark.parametrize('reform, rvars, expected', [
    # current law: Form 1040 line 1 wages exclude DC pension contributions
    pytest.param(None, PENCON_AGIINC_ITEMS,
                 (72000., 72000., 0.), id='current law'),
    # reform: Form 1040 line 1 wages are 72000 + 5000 + 3000
    pytest.param(PENCON_TAXABLE_REFORM, PENCON_AGIINC_ITEMS,
                 (80000., 80000., 0.), id='reform'),
    # reform: Pub. 915 worksheet line 7 is 80000 + 0.5 * 20000, because
    # the reform raises Form 1040 line 1 wages
    pytest.param(PENCON_TAXABLE_REFORM,
                 {**PENCON_AGIINC_ITEMS, 'e02400': 20000.},
                 (90000., 80000., 0.), id='reform social security modagi'),
])
def test_AGIIncome_pencon_taxable(call_calcfunc, reform, rvars, expected):
    """
    Tests the AGIIncome function under the dc_ee_pencon_taxable reform
    """
    actual = call_calcfunc('AGIIncome', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# FICA wages are 45000 + 5000 = 50000 for the taxpayer and
# 27000 + 3000 = 30000 for the spouse, under both current law and the
# reform: wage FICA = 0.153 * 80000 = 12240; employer shares are
# 0.0765 * 50000 = 3825 and 0.0765 * 30000 = 2295;
# OASDI = 0.124 * 80000 = 9920; no self-employment income.
PENCON_PAYROLL_ITEMS = {
    'e00200p': 45000., 'e00200s': 27000.,
    'pencon_p': 5000., 'pencon_s': 3000.,
}


@pytest.mark.parametrize('reform, rvars, expected', [
    # current law: earned income excludes DC pension contributions:
    # 45000 + 27000 = 72000
    pytest.param(None, PENCON_PAYROLL_ITEMS,
                 (0., 12240., 3825., 2295., 12240., 0., 0., 9920.,
                  72000., 45000., 27000.),
                 id='current law'),
    # reform: earned income includes DC pension contributions:
    # 50000 + 30000 = 80000, while all payroll taxes are unchanged
    pytest.param(PENCON_TAXABLE_REFORM, PENCON_PAYROLL_ITEMS,
                 (0., 12240., 3825., 2295., 12240., 0., 0., 9920.,
                  80000., 50000., 30000.),
                 id='reform'),
])
def test_EI_PayrollTax_pencon_taxable(call_calcfunc, reform, rvars,
                                      expected):
    """
    Tests the EI_PayrollTax function under the dc_ee_pencon_taxable reform
    """
    actual = call_calcfunc('EI_PayrollTax', reform=reform, **rvars)
    assert np.allclose(actual, expected), f'{actual} != {expected}'


# The EITC function takes earned income (earned) and AGI (c00100) as
# arguments, so this test chains the EI_PayrollTax, AGIIncome, and EITC
# functions to check that the dc_ee_pencon_taxable reform raises both
# EITC income measures.  The single filer has one qualifying child,
# wages of 25000, and DC pension contributions of 3000; with no other
# income and no adjustments, AGI equals the AGIIncome ymod1 result.
# The 2025 one-child EITC has a 4328 maximum credit, a 23350 phase-out
# start, and a 0.1598 phase-out rate.
PENCON_EITC_ITEMS = {'e00200': 25000., 'e00200p': 25000., 'pencon_p': 3000.}


@pytest.mark.parametrize('reform, expected', [
    # current law: earned income and AGI are 25000, so the credit is
    # 4328 - 0.1598 * (25000 - 23350)
    pytest.param(None, (25000., 25000., 4064.33), id='current law'),
    # reform: earned income and AGI are 25000 + 3000 = 28000, so the
    # credit is 4328 - 0.1598 * (28000 - 23350)
    pytest.param(PENCON_TAXABLE_REFORM, (28000., 28000., 3584.93),
                 id='reform'),
])
def test_EITC_pencon_taxable(call_calcfunc, reform, expected):
    """
    Tests the EITC for a single filer under the dc_ee_pencon_taxable reform
    """
    items = PENCON_EITC_ITEMS
    earned = call_calcfunc(
        'EI_PayrollTax', reform=reform,
        e00200p=items['e00200p'], pencon_p=items['pencon_p'],
    )[8]
    agi = call_calcfunc(
        'AGIIncome', reform=reform, MARS=1,
        e00200=items['e00200'], pencon_p=items['pencon_p'],
    )[1]
    eitc = call_calcfunc(
        'EITC', reform=reform, MARS=1, EIC=1, earned=earned,
        earned_p=earned, c00100=agi,
    )
    actual = (earned, agi, eitc)
    assert np.allclose(actual, expected), f'{actual} != {expected}'
