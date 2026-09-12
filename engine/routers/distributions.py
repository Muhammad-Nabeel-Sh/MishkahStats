"""Distribution explorer endpoints — port of the legacy Distributions mini-app."""

from fastapi import APIRouter, Depends, HTTPException

from distributions import (
    catalog,
    clt_sim,
    fit_distributions,
    generate,
    generate_csv,
    overlay,
    patterned,
    plot_distribution,
    probability,
    quantile,
    sampling,
)
from routers.deps import get_datasets
from schemas import (
    CltRequest,
    DistributionPlotRequest,
    FitRequest,
    GenerateRequest,
    OverlayRequest,
    PatternedRequest,
    ProbabilityRequest,
    SamplingRequest,
)

router = APIRouter()


@router.get("/api/distributions/catalog")
def distributions_catalog():
    return catalog()


@router.post("/api/distributions/plot")
def distributions_plot(body: DistributionPlotRequest):
    try:
        return plot_distribution(body.dist_id, body.params)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/api/distributions/probability")
def distributions_probability(body: ProbabilityRequest):
    try:
        if body.mode == "prob":
            v = probability(body.dist_id, body.params, body.value)
            return {"value": v,
                    "text": f"P(X ≤ {body.value:g}) = {v:.4f}"}
        v = quantile(body.dist_id, body.params, body.value)
        return {"value": v,
                "text": f"x for P(X ≤ x) = {body.value:g}: {v:.4f}"}
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/api/distributions/clt")
def distributions_clt(body: CltRequest):
    return clt_sim(
        source=body.source,
        params=body.params,
        n=body.n,
        reps=body.reps,
        bins=body.bins,
        show_normal=body.show_normal,
        show_qq=body.show_qq,
        seed=body.seed,
    )


@router.post("/api/distributions/overlay")
def distributions_overlay(body: OverlayRequest):
    try:
        return overlay(body.dist1, body.params1, body.dist2, body.params2)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/api/distributions/sampling")
def distributions_sampling(body: SamplingRequest):
    try:
        return sampling(body.dist, body.n, body.bins, body.params, body.seed)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/api/distributions/generate")
def distributions_generate(body: GenerateRequest):
    try:
        return generate(
            dist=body.dist,
            params=body.params,
            rows=body.rows,
            cols=body.cols,
            seed=body.seed if body.fixed_seed else None,
            clamp_min=body.clamp_min,
            clamp_max=body.clamp_max,
            round_decimals=body.round_decimals,
            force_int=body.force_int,
        )
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/api/distributions/generate-csv")
def distributions_generate_csv(body: GenerateRequest):
    try:
        csv_text = generate_csv(
            dist=body.dist,
            params=body.params,
            rows=body.rows,
            cols=body.cols,
            seed=body.seed if body.fixed_seed else None,
            clamp_min=body.clamp_min,
            clamp_max=body.clamp_max,
            round_decimals=body.round_decimals,
            force_int=body.force_int,
        )
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"csv": csv_text}


@router.post("/api/distributions/patterned")
def distributions_patterned(body: PatternedRequest):
    try:
        return patterned(
            kind=body.kind,
            values=body.values,
            start=body.start,
            end=body.end,
            step=body.step,
            repeat_each=body.repeat_each,
            repeat_sequence=body.repeat_sequence,
            groups=body.groups,
            shuffle=body.shuffle,
            seed=body.seed,
            alphabet=body.alphabet,
            length_min=body.length_min,
            length_max=body.length_max,
            count=body.count,
            cols=body.cols,
            probs=body.probs,
            gc_target=body.gc_target,
            no_repeat=body.no_repeat,
            unique=body.unique,
            case=body.case,
            separator=body.separator,
            prefix=body.prefix,
            suffix=body.suffix,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/api/distributions/fit")
def distributions_fit(body: FitRequest, datasets=Depends(get_datasets)):
    try:
        df = datasets.get_df(body.dataset_id, columns=[body.column],
                             max_rows=body.max_rows)
        data = df[body.column].tolist()
    except (KeyError, ValueError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    try:
        return fit_distributions(data, body.candidates or None)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
