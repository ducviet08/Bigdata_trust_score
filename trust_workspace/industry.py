"""Industry scoring contract 2.3. Ratios stay exact until report serialization."""
import json
from fractions import Fraction
from pathlib import Path

SPEC = json.loads(Path(__file__).with_name("industries.json").read_text(encoding="utf8"))
PROFILES = SPEC["profiles"]


def display(x):
    if x is not None:
        return int(Fraction(x) * 100 + Fraction(1, 2)) / 100


def counts(expected, passed=0, failed=0, errors=0):
    known = passed + failed
    if min(passed, failed, errors, expected - known - errors) < 0:
        raise ValueError("Số lượng đối tượng không hợp lệ")
    return dict(E=expected, P=passed, B=failed, U=expected-known-errors, T=errors,
                x=Fraction(100*passed, known) if known else None,
                c=Fraction(known, expected) if expected else 0)


def aggregate(industry, measurements, *, critical=(), review=(), pending=(), errors=(), exempt=()):
    groups = {}
    criteria = {}
    weight = verified = points = 0
    missing = list(pending)
    faults = list(errors)
    flags = list(review)
    partial = False
    for code, (s, a, b, required) in PROFILES[industry].items():
        if s <= 0 or b <= a:
            raise ValueError("Cấu hình sai: " + code)
        if code in exempt:
            continue
        item = measurements.get(code, dict(E=None, P=0, B=0, U=None, T=0, x=None, c=0)).copy()
        x, c = item.pop("x"), Fraction(item.pop("c"))
        if not 0 <= c <= 1 or (x is None) != (c == 0) or (x is not None and not 0 <= x <= 100):
            raise ValueError("Kết quả sai: " + code)
        value = None if x is None else max(0, min(100, 100*(Fraction(x)-a)/(b-a)))
        if required and c < 1:
            missing.append(code)
        if item.get("T"):
            (faults if required else flags).append(code)
            partial |= not required
        weight += s
        verified += s*c
        amount = s*c*(value or 0)
        points += amount
        group = groups.setdefault(code[0], dict(weight=0, verified=0, points=0))
        group["weight"] += s
        group["verified"] += s*c
        group["points"] += amount
        criteria[code] = dict(item, code=code, name=SPEC["rules"][code]["name"],
                              swing=s, required=bool(required), raw_score=display(x),
                              value=display(value), coverage_ratio=float(c), contribution=amount,
                              loss=s*c*100-amount, missing_weight=display(s*(1-c)),
                              findings=item.get("findings", []), evidence_refs=item.get("evidence_refs", []))
    if not weight:
        raise ValueError("Không còn tiêu chí áp dụng")
    for item in criteria.values():
        for key in ("loss","contribution"):
            item[key] = display(item[key]/verified) if verified else None
    coverage = Fraction(100*verified,weight)
    score = points/verified if verified else None
    if critical:
        status = "CRITICAL"
    elif faults:
        status = "ERROR"
    elif missing or score is None or coverage < 80:
        status = "INSUFFICIENT_EVIDENCE"
    elif score < 75:
        status = "FAIL"
    elif score < 90 or flags:
        status = "REVIEW"
    else:
        status = "PASS"
    published = display(score) if status in ("PASS","REVIEW","FAIL") else None
    for group in groups.values():
        mass = group.pop("verified")
        total = group.pop("points")
        group["coverage"] = display(100*mass/group["weight"])
        group["score"] = display(total/mass) if mass else None
    return dict(groups=groups,industry_code=industry, profile_version=SPEC["version"], criteria=criteria,
                coverage=display(coverage), observed_dts=display(score), published_score=published,
                final_status=status, partial=partial, critical=list(critical), pending=missing,
                review=flags, errors=faults, exempt=list(exempt), can_proceed=status=="PASS" and industry not in ("TC","YT"))
