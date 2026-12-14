"""Epidemiology calculator endpoints."""

from __future__ import annotations

from typing import Any, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

router = APIRouter()


# ── Request schemas ───────────────────────────────────────────────────

class TwoByTwoRequest(BaseModel):
    a: int = 0
    b: int = 0
    c: int = 0
    d: int = 0
    alpha: float = 0.05


class DiagnosticAccuracyRequest(BaseModel):
    tp: int = 0
    fp: int = 0
    fn: int = 0
    tn: int = 0
    prevalence: Optional[float] = None


class PrevalenceAdjustedRequest(BaseModel):
    sensitivity: float = 0.85
    specificity: float = 0.90
    prevalence: float = 0.10
    population: int = 10000


class StratumData(BaseModel):
    a: int = 0
    b: int = 0
    c: int = 0
    d: int = 0


class StratifiedAnalysisRequest(BaseModel):
    tables: List[StratumData] = Field(default_factory=list)
    alpha: float = 0.05


class MisclassificationRequest(BaseModel):
    observed_or: float = 2.0
    sens_exposure: float = 1.0
    spec_exposure: float = 1.0
    sens_outcome: float = 1.0
    spec_outcome: float = 1.0


class EValueRequest(BaseModel):
    estimate: float = 2.0
    is_rr: bool = True
    ci_lower: Optional[float] = None
    ci_upper: Optional[float] = None
    rare_outcome: bool = False
    baseline_risk: Optional[float] = None


class SampleSizeCohortRequest(BaseModel):
    rr: float = 2.0
    risk_unexposed: float = 0.20
    alpha: float = 0.05
    power: float = 0.80
    ratio: float = 1.0


class SampleSizeCaseControlRequest(BaseModel):
    or_val: float = 2.0
    prob_exposed_control: float = 0.30
    alpha: float = 0.05
    power: float = 0.80
    ratio: float = 1.0


class SampleSizePrevalenceRequest(BaseModel):
    prevalence: float = 0.30
    margin: float = 0.05
    alpha: float = 0.05
    design_effect: float = 1.0


# ── Endpoints ─────────────────────────────────────────────────────────

@router.post("/api/epi/2x2")
def epi_two_by_two(body: TwoByTwoRequest):
    from epidemiology import two_by_two_measures
    return two_by_two_measures(body.a, body.b, body.c, body.d, body.alpha)


@router.post("/api/epi/diagnostic")
def epi_diagnostic(body: DiagnosticAccuracyRequest):
    from epidemiology import diagnostic_accuracy
    return diagnostic_accuracy(body.tp, body.fp, body.fn, body.tn, body.prevalence)


@router.post("/api/epi/prevalence-adjusted")
def epi_prevalence_adjusted(body: PrevalenceAdjustedRequest):
    from epidemiology import prevalence_adjusted
    return prevalence_adjusted(body.sensitivity, body.specificity, body.prevalence, body.population)


@router.post("/api/epi/stratified")
def epi_stratified(body: StratifiedAnalysisRequest):
    from epidemiology import stratified_analysis
    tables = [t.model_dump() for t in body.tables]
    return stratified_analysis(tables, body.alpha)


@router.post("/api/epi/misclassification")
def epi_misclassification(body: MisclassificationRequest):
    from epidemiology import misclassification_bias
    return misclassification_bias(
        body.observed_or, body.sens_exposure, body.spec_exposure,
        body.sens_outcome, body.spec_outcome,
    )


@router.post("/api/epi/e-value")
def epi_e_value(body: EValueRequest):
    from epidemiology import e_value
    return e_value(body.estimate, body.is_rr, body.ci_lower, body.ci_upper,
                   body.rare_outcome, body.baseline_risk)


@router.post("/api/epi/sample-size/cohort")
def epi_sample_size_cohort(body: SampleSizeCohortRequest):
    from epidemiology import sample_size_cohort
    return sample_size_cohort(body.rr, body.risk_unexposed, body.alpha, body.power, body.ratio)


@router.post("/api/epi/sample-size/case-control")
def epi_sample_size_case_control(body: SampleSizeCaseControlRequest):
    from epidemiology import sample_size_case_control
    return sample_size_case_control(body.or_val, body.prob_exposed_control, body.alpha, body.power, body.ratio)


@router.post("/api/epi/sample-size/prevalence")
def epi_sample_size_prevalence(body: SampleSizePrevalenceRequest):
    from epidemiology import sample_size_prevalence
    return sample_size_prevalence(body.prevalence, body.margin, body.alpha, body.design_effect)


# ── Request schemas for new functions ────────────────────────────────

class CumulativeIncidenceRequest(BaseModel):
    cases: int = 0
    population_at_risk: int = 1
    follow_up_time: Optional[float] = None
    alpha: float = 0.05


class IncidenceRateRequest(BaseModel):
    cases: int = 0
    person_time: float = 1.0
    multiplier: float = 1000
    alpha: float = 0.05


class NNHRequest(BaseModel):
    risk_exposed: float = 0.5
    risk_unexposed: float = 0.3


class SMRRequest(BaseModel):
    observed: int = 0
    expected: float = 1.0
    alpha: float = 0.05


class DSRRequest(BaseModel):
    observed_counts: List[int] = Field(default_factory=list)
    study_pop: List[float] = Field(default_factory=list)
    standard_pop: List[float] = Field(default_factory=list)
    standard_rates: List[float] = Field(default_factory=list)
    multiplier: float = 100000
    alpha: float = 0.05


class ISRRequest(BaseModel):
    observed_counts: List[int] = Field(default_factory=list)
    reference_rates: List[float] = Field(default_factory=list)
    study_pop: List[int] = Field(default_factory=list)
    multiplier: float = 100000


class RateRatioRequest(BaseModel):
    cases_e: int = 0
    pt_e: float = 1.0
    cases_u: int = 0
    pt_u: float = 1.0
    alpha: float = 0.05


class RateDifferenceRequest(BaseModel):
    cases_e: int = 0
    pt_e: float = 1.0
    cases_u: int = 0
    pt_u: float = 1.0
    multiplier: float = 1000
    alpha: float = 0.05


class PrevalenceRequest(BaseModel):
    cases: int = 0
    population: int = 1
    alpha: float = 0.05


class PORRequest(BaseModel):
    cases_exp: int = 0
    non_cases_exp: int = 1
    cases_unexp: int = 0
    non_cases_unexp: int = 1
    alpha: float = 0.05


class PrevalenceRatioRequest(BaseModel):
    cases_exp: int = 0
    n_exp: int = 1
    cases_unexp: int = 0
    n_unexp: int = 1
    alpha: float = 0.05


class AttributableFractionsRequest(BaseModel):
    a: int = 0
    b: int = 1
    c: int = 0
    d: int = 1


class ImpactFractionRequest(BaseModel):
    cases_observed: int = 100
    risk_exposed: float = 0.3
    risk_unexposed: float = 0.1
    prevalence_exposure: float = 0.4


class MultiWaySensitivityRequest(BaseModel):
    base_or: float = 2.0
    params: List[dict] = Field(default_factory=list)


class ReclassificationRequest(BaseModel):
    events: List[dict] = Field(default_factory=list)
    non_events: List[dict] = Field(default_factory=list)
    cutoffs_old: List[float] = Field(default_factory=list)
    cutoffs_new: List[float] = Field(default_factory=list)


class CIFRequest(BaseModel):
    events: List[dict] = Field(default_factory=list)
    times: List[float] = Field(default_factory=list)


class GraysTestRequest(BaseModel):
    cif_group1: List[float] = Field(default_factory=list)
    cif_group2: List[float] = Field(default_factory=list)
    weights: Optional[List[float]] = None


class PoissonRegressionRequest(BaseModel):
    events: List[int] = Field(default_factory=list)
    person_time: List[float] = Field(default_factory=list)
    covariates: dict = Field(default_factory=dict)
    alpha: float = 0.05


class KMCompetingRequest(BaseModel):
    times: List[float] = Field(default_factory=list)
    events: List[int] = Field(default_factory=list)
    censoring: List[int] = Field(default_factory=list)
    group_label: str = "All"


# ── New Endpoints ─────────────────────────────────────────────────────

@router.post("/api/epi/cumulative-incidence")
def epi_cumulative_incidence(body: CumulativeIncidenceRequest):
    from epidemiology import cumulative_incidence
    return cumulative_incidence(body.cases, body.population_at_risk, body.follow_up_time, body.alpha)


@router.post("/api/epi/incidence-rate")
def epi_incidence_rate(body: IncidenceRateRequest):
    from epidemiology import incidence_rate
    return incidence_rate(body.cases, body.person_time, body.multiplier, body.alpha)


@router.post("/api/epi/nnh")
def epi_nnh(body: NNHRequest):
    from epidemiology import nnh
    return nnh(body.risk_exposed, body.risk_unexposed)


@router.post("/api/epi/smr")
def epi_smr(body: SMRRequest):
    from epidemiology import smr_sir
    return smr_sir(body.observed, body.expected, body.alpha)


@router.post("/api/epi/dsr")
def epi_dsr(body: DSRRequest):
    from epidemiology import directly_standardized_rate
    return directly_standardized_rate(body.observed_counts, body.study_pop, body.standard_pop, body.multiplier,
                                      body.alpha)


@router.post("/api/epi/isr")
def epi_isr(body: ISRRequest):
    from epidemiology import indirectly_standardized_rate
    return indirectly_standardized_rate(body.observed_counts, body.reference_rates, body.study_pop, body.multiplier)


@router.post("/api/epi/rate-ratio")
def epi_rate_ratio(body: RateRatioRequest):
    from epidemiology import rate_ratio
    return rate_ratio(body.cases_e, body.pt_e, body.cases_u, body.pt_u, body.alpha)


@router.post("/api/epi/rate-difference")
def epi_rate_difference(body: RateDifferenceRequest):
    from epidemiology import rate_difference
    return rate_difference(body.cases_e, body.pt_e, body.cases_u, body.pt_u, body.multiplier, body.alpha)


@router.post("/api/epi/prevalence")
def epi_prevalence(body: PrevalenceRequest):
    from epidemiology import prevalence_measures
    return prevalence_measures(body.cases, body.population, body.alpha)


@router.post("/api/epi/prevalence-odds-ratio")
def epi_por(body: PORRequest):
    from epidemiology import prevalence_odds_ratio
    return prevalence_odds_ratio(body.cases_exp, body.non_cases_exp, body.cases_unexp, body.non_cases_unexp, body.alpha)


@router.post("/api/epi/prevalence-ratio")
def epi_prevalence_ratio(body: PrevalenceRatioRequest):
    from epidemiology import prevalence_ratio
    return prevalence_ratio(body.cases_exp, body.n_exp, body.cases_unexp, body.n_unexp, body.alpha)


@router.post("/api/epi/attributable-fractions")
def epi_attributable_fractions(body: AttributableFractionsRequest):
    from epidemiology import attributable_fractions
    return attributable_fractions(body.a, body.b, body.c, body.d)


@router.post("/api/epi/impact-fraction")
def epi_impact_fraction(body: ImpactFractionRequest):
    from epidemiology import impact_fraction
    return impact_fraction(body.cases_observed, body.risk_exposed, body.risk_unexposed, body.prevalence_exposure)


@router.post("/api/epi/multi-way-sensitivity")
def epi_multi_way_sensitivity(body: MultiWaySensitivityRequest):
    from epidemiology import multi_way_sensitivity
    return multi_way_sensitivity(body.base_or, body.params)


@router.post("/api/epi/reclassification")
def epi_reclassification(body: ReclassificationRequest):
    from epidemiology import reclassification_metrics
    return reclassification_metrics(body.events, body.non_events, body.cutoffs_old, body.cutoffs_new)


@router.post("/api/epi/cif")
def epi_cif(body: CIFRequest):
    from epidemiology import cumulative_incidence_competing
    return cumulative_incidence_competing(body.events, body.times)


@router.post("/api/epi/grays-test")
def epi_grays_test(body: GraysTestRequest):
    from epidemiology import grays_test
    return grays_test(body.cif_group1, body.cif_group2, body.weights)


@router.post("/api/epi/poisson-regression")
def epi_poisson_regression(body: PoissonRegressionRequest):
    from epidemiology import poisson_rate_regression
    return poisson_rate_regression(body.events, body.person_time, body.covariates, body.alpha)


@router.post("/api/epi/km-competing")
def epi_km_competing(body: KMCompetingRequest):
    from epidemiology import kaplan_meier_competing
    return kaplan_meier_competing(body.times, body.events, body.censoring, body.group_label)
