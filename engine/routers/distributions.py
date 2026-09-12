"""Distribution explorer endpoints — port of the legacy Distributions mini-app."""

from fastapi import APIRouter, HTTPException

from distributions import (
    catalog,
    clt_sim,
    generate,
    overlay,
    plot_distribution,
    sampling,
)
from schemas import (
    CltRequest,
    DistributionPlotRequest,
    GenerateRequest,
    OverlayRequest,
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
        return sampling(body.dist, body.n, body.bins)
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
