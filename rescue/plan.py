"""One order per case. Prefer an explicit review over a speculative match."""
from collections import defaultdict
from datetime import date, timedelta
from hashlib import sha256


def resolve(documents, day):
    groups = defaultdict(list)
    policies = []
    for d in documents:
        f = d["fields"]
        if d["kind"] == "policy":
            policies.append(d)
            continue
        key = (f["merchant_id"] + "/" + f["order"]
               if f.get("merchant_id") and f.get("order") else "?" + d["name"])
        groups[key].append(d)

    for key, docs in groups.items():
        identity = sha256(key.encode()).hexdigest()[:16]
        purchase, issues = {}, []
        for field in ("merchant", "merchant_id", "order", "product", "sku", "currency",
                      "minor", "purchased", "delivered"):
            values = {d["fields"][field] for d in docs if field in d["fields"]
                      and (field != "delivered" or d["kind"] == "delivery")}
            if len(values) > 1:
                issues.append("Conflicting " + field.replace("_", " "))
            purchase[field] = values.pop() if len(values) == 1 else None

        merchant, bought = purchase["merchant_id"], purchase["purchased"]
        delivered = purchase["delivered"]
        candidates = []
        if not merchant or not purchase["order"]:
            issues.append("Verify merchant ID and order number")
        if not bought:
            issues.append("Verify purchase date")
        elif bought > day.isoformat() or (delivered and not bought <= delivered <= day.isoformat()):
            issues.append("Check the purchase and delivery dates")
        if merchant and bought:
            for d in policies:
                p = d["fields"]
                if p.get("merchant_id") != merchant:
                    continue
                if (not p.get("valid_from") or not p.get("valid_through")
                        or p["valid_from"] > p["valid_through"]
                        or p["valid_from"] <= bought <= p["valid_through"]):
                    candidates.append(d)
            if not candidates:
                issues.append("No policy verified for this merchant and purchase date")
            if len(candidates) > 1:
                terms = [f"{d['fields'].get('days', '?')} days from {d['fields'].get('starts', '?')}"
                         for d in candidates]
                issues.append("Multiple policies cover this purchase · " + " vs ".join(terms))
        policy = candidates[0]["fields"] if len(candidates) == 1 else None
        for candidate in candidates:
            terms = candidate["fields"]
            issues.extend(terms.get("issues", []))
            if "issue" in terms:  # retained decisions from the audited schema
                issues.append(terms["issue"])
        if policy and policy["merchant"] != purchase["merchant"]:
            issues.append("Verify the merchant name against its ID")

        deadline, rule = None, ""
        missing = []
        if not issues:
            proofs = {d["kind"] for d in docs
                      if (d["kind"] != "delivery" or d["fields"].get("delivered"))
                      and (d["kind"] != "receipt" or
                           (d["fields"].get("minor", 0) > 0 and d["fields"].get("purchased")))}
            required = set(policy["required"])
            if policy["starts"] == "delivery":
                required.add("delivery")
            missing = sorted(required - proofs)
            start = delivered if policy["starts"] == "delivery" else bought
            if start and (policy["starts"] == "purchase" or "delivery" in proofs):
                deadline = date.fromisoformat(start) + timedelta(days=int(policy["days"]))
                rule = f"{policy['days']} calendar days from {policy['starts']} on {start}"
                if "extension" in policy:
                    first, last, until = policy["extension"]
                    if first <= bought <= last and until > deadline.isoformat():
                        rule += f". Holiday extension moves {deadline} to {until}"
                        deadline = date.fromisoformat(until)

        remaining = (deadline - day).days if deadline else None
        if issues:
            state = "AMBIGUOUS"
            actions = ["Compare the source documents and confirm the disputed terms before planning a return."]
        elif deadline and deadline < day:
            state = "EXPIRED"
            missing = []
            actions = ["Check for an updated policy or an exception before ruling out an exchange."]
        elif missing:
            state = "MISSING_PROOF"
            actions = [f"Locate the {item} record for order {purchase['order']}." for item in missing]
            actions.append("Add the evidence and run the review again.")
        else:
            state = "READY"
            actions = [f"Gather the required proof for order {purchase['order']}.",
                       f"Check item condition and confirm return instructions by {deadline}."]
        yield dict(id=identity, purchase=purchase, policy=policy,
                   policy_ids=[d["id"] for d in candidates], state=state,
                   deadline=deadline.isoformat() if deadline else None,
                   rule=rule, issues=issues, missing=missing, actions=actions,
                   evidence=[d["id"] for d in docs + candidates],
                   urgent=remaining is not None and 0 <= remaining <= 3)
