"""Rule-based scoring, independent of storage, UI and ML."""
from math import isclose, isfinite

DIMENSIONS = ("DQ", "LIN", "PRO", "FRE", "SEC", "ACC", "OWN", "DOC", "INC")


def _weight(value):
    if not isinstance(value, (int, float)) or not isfinite(value) or value < 0:
        raise ValueError("Invalid weight")
    return value


def composite(rules):
    """Combine weighted subrules; NA is excluded only when explicitly allowed."""
    active = []
    for rule in rules:
        w = _weight(rule["weight"])
        if rule["status"] == "NOT_APPLICABLE":
            if not rule.get("allow_not_applicable") or not rule.get("reason"):
                raise ValueError("NA requires permission and reason")
            continue
        status = rule["status"]
        if status == "VALID":
            s = rule["score"]
            if not isinstance(s, (float, int)) or not isfinite(s) or not 0 <= s <= 1:
                raise ValueError("Invalid score")
            active.append((w, s, 1))
        elif status in ("MISSING", "STALE", "ERROR"):
            active.append((w, 0, 0))
        else:
            raise ValueError("Invalid rule status")
    if not active:
        return {"status": "NOT_APPLICABLE", "score": None, "coverage": None}
    total = sum(w for w, _, _ in active)
    if total <= 0:
        raise ValueError("No positive applicable weight")
    score = sum(w * s for w, s, _ in active) / total
    coverage = sum(w * c for w, _, c in active) / total
    status = "VALID" if isclose(coverage, 1) else "PARTIAL" if coverage > 0 else (
        "ERROR" if any(r["status"] == "ERROR" for r in rules) else
        "STALE" if any(r["status"] == "STALE" for r in rules) else "MISSING")
    return {"status": status, "score": score, "coverage": coverage}


def evaluate(policy, results, severe=False, minimum_coverage=0.8, suitable=85, caution=70):
    """Evaluate expected checks; absent results count as missing evidence."""
    if set(policy) != set(DIMENSIONS) or set(results) - set(DIMENSIONS):
        raise ValueError("Exactly nine dimensions required")
    if not isclose(sum(_weight(policy[d]["weight"]) for d in DIMENSIONS), 1, abs_tol=1e-9):
        raise ValueError("Dimension weights must sum to one")
    rows, total_weight, weighted_score, weighted_coverage = [], 0, 0, 0
    for code in DIMENSIONS:
        config = policy[code]
        checks = config["checks"]
        if not checks or not isclose(sum(_weight(c["weight"]) for c in checks), 1, abs_tol=1e-9):
            raise ValueError("Check weights must sum to one")
        names = [c["code"] for c in checks]
        if len(names) != len(set(names)) or set(results.get(code, {})) - set(names):
            raise ValueError("Invalid check codes")
        entries = []
        for check in checks:
            entry = results.get(code, {}).get(check["code"], {"status": "MISSING"})
            status = entry["status"]
            if status == "NOT_APPLICABLE":
                if not check.get("allow_not_applicable") or not entry.get("reason"):
                    raise ValueError("NA requires permission and reason")
                continue
            if status == "VALID":
                score, coverage = entry["score"], 1
            elif status == "PARTIAL":
                score, coverage = entry["score"], entry["coverage"]
                if not 0 < coverage < 1:
                    raise ValueError("Invalid partial coverage")
            elif status in ("MISSING", "STALE", "ERROR"):
                score, coverage = 0, 0
            else:
                raise ValueError("Invalid status")
            if not isinstance(score, (int, float)) or not isfinite(score) or not 0 <= score <= 1:
                raise ValueError("Invalid score")
            entries.append((check, status, score, coverage))
        denominator = sum(c["weight"] for c, _, _, _ in entries)
        if entries and denominator <= 0:
            raise ValueError("No positive applicable check weight")
        if not entries:
            rows.append({"code": code, "score": None, "coverage": None, "status": "NOT_APPLICABLE", "lost_points": 0})
            continue
        score = sum(c["weight"] * s for c, _, s, _ in entries) / denominator
        coverage = sum(c["weight"] * v for c, _, _, v in entries) / denominator
        states = [state for _, state, _, _ in entries]
        status = "COMPLETE" if all(x == "VALID" for x in states) else "PARTIAL" if coverage > 0 else "ERROR" if "ERROR" in states else "STALE" if "STALE" in states else "MISSING"
        effective = config["weight"] * denominator
        total_weight += effective
        weighted_score += effective * score
        weighted_coverage += effective * coverage
        rows.append({"code": code, "score": 100 * score, "coverage": 100 * coverage, "status": status, "_weight": effective})
    if total_weight <= 0:
        raise ValueError("No applicable positive weights")
    score = 100 * weighted_score / total_weight
    coverage = 100 * weighted_coverage / total_weight
    for row in rows:
        if row["status"] != "NOT_APPLICABLE":
            row["lost_points"] = row.pop("_weight") * (100 - row["score"]) / total_weight
    if not 0 <= minimum_coverage <= 1 or not 0 <= caution <= suitable <= 100:
        raise ValueError("Invalid recommendation thresholds")
    if coverage < 100 * minimum_coverage:
        recommendation = "INSUFFICIENT_EVIDENCE"
    elif severe or score < caution:
        recommendation = "NOT_RECOMMENDED"
    elif score < suitable:
        recommendation = "USE_WITH_CAUTION"
    else:
        recommendation = "SUITABLE"
    return {"score": score, "coverage": coverage, "recommendation": recommendation, "severe_alert": bool(severe), "dimensions": rows}
