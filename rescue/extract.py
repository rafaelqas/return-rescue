import re
from datetime import date
from decimal import Decimal
from io import BytesIO

from pypdf import PdfReader

from .sources import MAX_SIZE, validate_name

KINDS = {"Receipt": "receipt", "Order confirmation": "confirmation",
         "Order details": "order", "Delivery record": "delivery", "Return policy": "policy"}
COMMON = {"merchant_id", "merchant"}
PURCHASE = {"order", "sku", "product", "total", "purchased", "delivered"}
POLICY = {"valid_from", "valid_through", "starts", "days", "proof", "holiday"}
DATE = r"20\d\d-\d\d-\d\d"


def pages(name, raw):
    validate_name(name)
    if not 0 < len(raw) <= MAX_SIZE:
        raise ValueError("Invalid document size")
    if name.endswith(".pdf"):
        if not raw.startswith(b"%PDF-"):
            raise ValueError("Invalid PDF header")
        reader = PdfReader(BytesIO(raw), strict=True)
        if reader.is_encrypted or not 1 <= len(reader.pages) <= 5:
            raise ValueError("Unsupported PDF")
        return [p.extract_text() for p in reader.pages]
    return [raw.decode("utf-8-sig")]


def valid_date(value):
    return bool(re.fullmatch(DATE, value)) and date.fromisoformat(value) is not None


def extract(name, raw):
    texts = pages(name, raw)
    if sum(map(len, texts)) > 16000:
        raise ValueError("Too much extracted text")
    fields, evidence = {}, []
    kind = None
    for page, text in enumerate(texts, 1):
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            if not kind:
                kind = KINDS.get(line)
                if not kind:
                    raise ValueError("Unknown document type")
                continue
            key, _, value = line.partition(":")
            key = key.lower().replace(" ", "_")
            value = value.strip()
            if (key not in COMMON | (POLICY if kind == "policy" else PURCHASE)
                    or key in fields or not re.fullmatch(r"[\w ,.'&()/\-]{1,96}", value)):
                raise ValueError("Unexpected or duplicate field")
            if key in {"order", "merchant_id", "sku"} and not re.fullmatch("[A-Za-z0-9_-]{1,40}", value):
                raise ValueError("Bad identifier")
            if key in {"purchased", "delivered", "valid_from", "valid_through"} and not valid_date(value):
                raise ValueError("Invalid date")
            fields[key] = value
            evidence.append(dict(page=page, excerpt=line, field=key, value=value))
    if not kind or not fields.get("merchant"):
        raise ValueError("Missing document heading or merchant")
    if kind == "policy":
        if not POLICY - {"holiday"} <= fields.keys():
            fields["issue"] = "Incomplete policy terms"
        elif (fields["valid_from"] > fields["valid_through"]
              or fields["starts"] not in ("purchase", "delivery")
              or not re.fullmatch("[1-9][0-9]{0,2}", fields["days"])):
            fields["issue"] = "Unclear policy window"
        if "holiday" in fields:
            match = re.fullmatch(f"({DATE}) to ({DATE}) until ({DATE})", fields["holiday"])
            try:
                if not match or not all(map(valid_date, match.groups())) or not match[1] <= match[2] <= match[3]:
                    raise ValueError
                fields["extension"] = match.groups()
            except ValueError:
                fields["issue"] = "Unresolved holiday exception"
        proof = sorted(set(s.strip() for s in fields.get("proof", "").split(",")))
        if not set(proof) <= set(KINDS.values()) - {"policy"}:
            fields["issue"] = "Unclear proof requirements"
        fields["required"] = proof
    elif "total" in fields:
        match = re.fullmatch(r"(USD|BRL|EUR|GBP) ([0-9]{1,9}\.[0-9]{2})", fields.pop("total"))
        if not match:
            raise ValueError("Expected a supported currency and two decimals")
        fields.update(currency=match[1], minor=int(Decimal(match[2]) * 100))
    return kind, fields, evidence
