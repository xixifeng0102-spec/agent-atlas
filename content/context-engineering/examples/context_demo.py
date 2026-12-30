"""离线示例，size 为虚构单位，政策内容为虚构材料。"""
POLICIES = [
    {"id": "flight-v1", "category": "flight", "current": False,
     "amount": 1000, "condition": "普通舱", "clause": "§2", "size": 21},
    {"id": "flight-v2", "category": "flight", "current": True,
     "amount": 1200, "condition": "普通舱", "clause": "§3", "size": 24},
    {"id": "rail-v2", "category": "rail", "current": True,
     "amount": 800, "condition": "二等座", "clause": "§4", "size": 18},
]


def assemble(category, budget):
    for record in POLICIES:
        if record["current"] and record["category"] == category:
            if record["size"] > budget:
                return {"state": "needs_evidence", "candidate": record["id"]}
            evidence = {field: record[field] for field in ("id", "clause", "amount", "condition")}
            return {"state": "ready", "evidence": evidence}
    return {"state": "needs_evidence", "candidate": None}


if __name__ == "__main__":
    good = assemble("flight", 100 - 25 - 20)
    too_long = assemble("flight", 23)
    assert good["evidence"] == {"id": "flight-v2", "clause": "§3", "amount": 1200, "condition": "普通舱"}
    assert too_long == {"state": "needs_evidence", "candidate": "flight-v2"}
    assert assemble("hotel", 55) == {"state": "needs_evidence", "candidate": None}
    print(good)
    print(too_long)
