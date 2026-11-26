from datetime import datetime
from math import exp, isfinite
import re


def timestamp(value):
    # PowerShell emits seven fractional digits. Python 3.8 accepts microseconds.
    value = re.sub(r"(?<=\d)\.(\d+)(?=Z|[+-]\d\d:\d\d$|$)",
                   lambda m: "." + m.group(1)[:6].ljust(6,"0"), value)
    t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError("Thiếu múi giờ")
    return t


def number(value):
    n = float(value)
    if not isfinite(n) or n < 0:
        raise ValueError("Giá trị số ngoài miền cho phép")
    return n


def assess(code, record, now):
    if not record["reference"].strip() or record["scope"] not in ("PLATFORM","PUBLISHER","DATASET_COPY"):
        raise ValueError("Thiếu nguồn hoặc sai phạm vi bằng chứng")
    if timestamp(record["observed_at"]) > now:
        raise ValueError("Thời điểm quan sát trong tương lai")
    if record.get("expires_at") and timestamp(record["expires_at"]) <= now:
        return dict(status="STALE",score=0,evidence=record)
    if code == "FRE.update_sla":
        age=(now-timestamp(record["source_updated_at"])).total_seconds()/86400
        sla=number(record["sla_days"])
        if age<0 or sla==0:
            raise ValueError("Kiểm tra ngày cập nhật và SLA")
        score=exp(-number(record["lambda"])*max(0,age-sla)/sla)
    elif code == "INC.incident_risk":
        if record.get("register_complete") is not True:
            return dict(status="MISSING",score=0,evidence=record)
        tau=number(record["tau_days"])
        if tau==0:
            raise ValueError("tau_days phải dương")
        risk=0
        for item in record["incidents"]:
            days=(now-timestamp(item["occurred_at"])).total_seconds()/86400
            if days>=0 and timestamp(item["known_at"])<=now:
                factor=1
                if item.get("resolved_known_at") and timestamp(item["resolved_known_at"])<=now:
                    factor=number(item["resolution_factor"])
                    if factor>1:
                        raise ValueError("Hệ số xử lý vượt quá 1")
                risk+=number(item["severity"])*exp(-days/tau)*factor
        score=exp(-risk)
    else:
        passed,total=number(record["passed"]),number(record["total"])
        if total<=0 or passed>total:
            raise ValueError("Kiểm tra tử số và mẫu số")
        score=passed/total
    return dict(status="VALID",score=score,evidence=record)
