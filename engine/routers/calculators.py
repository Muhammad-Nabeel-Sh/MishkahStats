"""Calculator + effect-size conversion endpoints (audit S4)."""

import math

from fastapi import APIRouter

from calculators import calculate, get_spec, list_calculators
from schemas import CalculatorRequest, EffectSizeConvertRequest

router = APIRouter()


@router.get("/api/calculators")
def calculators_list():
    return list_calculators()


@router.get("/api/calculators/{calculator_id}/spec")
def calculator_spec(calculator_id: str):
    return get_spec(calculator_id)


@router.post("/api/calculators/{calculator_id}/calculate")
def calculator_calculate(calculator_id: str, body: CalculatorRequest):
    return calculate(calculator_id, body.as_dict())


@router.post("/api/calculators/effect-size-convert")
def effect_size_convert(body: EffectSizeConvertRequest):
    """Convert between effect size measures (d, r, OR, f, eta2, w)."""
    conversion = body.conversion
    params = body.params
    try:
        if conversion == "d_to_r":
            d = params["d"]
            r = d / math.sqrt(d ** 2 + 4)
            return {"result": round(r, 4), "label": "r"}
        elif conversion == "r_to_d":
            r = params["r"]
            d = 2 * r / math.sqrt(1 - r ** 2)
            return {"result": round(d, 4), "label": "d"}
        elif conversion == "d_to_or":
            d = params["d"]
            or_val = math.exp(d * math.pi / math.sqrt(3))
            return {"result": round(or_val, 4), "label": "OR"}
        elif conversion == "or_to_d":
            or_val = params["or"]
            d = math.log(or_val) * math.sqrt(3) / math.pi
            return {"result": round(d, 4), "label": "d"}
        elif conversion == "eta2_to_f":
            eta2 = params["eta2"]
            f_val = math.sqrt(eta2 / (1 - eta2))
            return {"result": round(f_val, 4), "label": "f"}
        elif conversion == "f_to_eta2":
            f_val = params["f"]
            eta2 = f_val ** 2 / (1 + f_val ** 2)
            return {"result": round(eta2, 4), "label": "\u03b7\u00b2"}
        elif conversion == "r2_to_f2":
            r2 = params["r2"]
            f2 = r2 / (1 - r2)
            return {"result": round(f2, 4), "label": "f\u00b2"}
        elif conversion == "f2_to_r2":
            f2 = params["f2"]
            r2 = f2 / (1 + f2)
            return {"result": round(r2, 4), "label": "R\u00b2"}
        elif conversion == "means_to_d":
            m1, m2, sd = params["m1"], params["m2"], params["sd"]
            d = abs(m1 - m2) / sd if sd > 0 else 0
            return {"result": round(d, 4), "label": "d"}
        elif conversion == "prop_to_d":
            p1, p2 = params["p1"], params["p2"]
            from statsmodels.stats.proportion import proportion_effectsize
            h = abs(proportion_effectsize(p2, p1))
            return {"result": round(h, 4), "label": "h"}
        elif conversion in ("prop_to_h", "h_from_prop"):
            p1, p2 = params["p1"], params["p2"]
            from statsmodels.stats.proportion import proportion_effectsize
            return {"result": round(abs(proportion_effectsize(p2, p1)), 4), "label": "h"}
        elif conversion == "rd_to_d":
            rd, p0 = params["rd"], params["p0"]
            if not (0 < p0 < 1):
                return {"error": "Baseline risk p0 must be between 0 and 1."}
            return {"result": round(rd / math.sqrt(p0 * (1 - p0)), 4), "label": "d"}
        elif conversion == "d_to_rd":
            d, p0 = params["d"], params["p0"]
            if not (0 < p0 < 1):
                return {"error": "Baseline risk p0 must be between 0 and 1."}
            return {"result": round(d * math.sqrt(p0 * (1 - p0)), 4), "label": "risk difference"}
        elif conversion == "or_to_rd":
            or_val, p0 = params["or"], params["p0"]
            if not (0 < p0 < 1) or or_val <= 0:
                return {"error": "p0 must be in (0,1) and OR must be positive."}
            p1 = or_val * p0 / (1 - p0 + or_val * p0)
            return {"result": round(p1 - p0, 4), "label": "risk difference"}
        elif conversion == "rd_to_or":
            rd, p0 = params["rd"], params["p0"]
            p1 = p0 + rd
            if not (0 < p0 < 1 and 0 < p1 < 1):
                return {"error": "p0 and p0 + RD must both be between 0 and 1."}
            return {"result": round((p1 / (1 - p1)) / (p0 / (1 - p0)), 4), "label": "OR"}
        elif conversion == "or_to_rr":
            or_val, p0 = params["or"], params["p0"]
            if not (0 < p0 < 1) or or_val <= 0:
                return {"error": "p0 must be in (0,1) and OR must be positive."}
            return {"result": round(or_val / (1 - p0 + p0 * or_val), 4), "label": "RR"}
        elif conversion == "rr_to_or":
            rr, p0 = params["rr"], params["p0"]
            if not (0 < p0 < 1) or rr <= 0:
                return {"error": "p0 must be in (0,1) and RR must be positive."}
            return {"result": round(rr * (1 - p0) / (1 - rr * p0), 4), "label": "OR"}
        elif conversion == "rr_to_rd":
            rr, p0 = params["rr"], params["p0"]
            if not (0 < p0 < 1) or rr <= 0:
                return {"error": "p0 must be in (0,1) and RR must be positive."}
            return {"result": round(p0 * (rr - 1), 4), "label": "risk difference"}
        elif conversion == "rd_to_rr":
            rd, p0 = params["rd"], params["p0"]
            if not (0 < p0 < 1):
                return {"error": "Baseline risk p0 must be between 0 and 1."}
            return {"result": round(1 + rd / p0, 4), "label": "RR"}
        elif conversion == "rr_to_d":
            rr, p0 = params["rr"], params["p0"]
            if not (0 < p0 < 1) or rr <= 0:
                return {"error": "p0 must be in (0,1) and RR must be positive."}
            or_val = rr * (1 - p0) / (1 - rr * p0)
            if or_val <= 0:
                return {"error": "The implied odds ratio is invalid."}
            return {"result": round(math.log(or_val) * math.sqrt(3) / math.pi, 4), "label": "d"}
        else:
            return {"error": f"Unknown conversion: {conversion}"}
    except Exception as e:
        return {"error": str(e)}