"""Generate the text-layer PDF fixture using only the standard library."""
from pathlib import Path

lines = ["Order confirmation", "Merchant ID: hearth", "Merchant: Hearth Supply",
         "Order: HS-1042", "Product: Ceramic Mug Set", "SKU: MG-12", "Purchased: 2026-12-19"]
content = "BT /F1 16 Tf 64 700 Td 25 TL " + " ".join(f"({line}) Tj T*" for line in lines) + " ET"
objects = ["<</Type/Catalog/Pages 2 0 R>>", "<</Type/Pages/Kids[3 0 R]/Count 1>>",
           "<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Resources<</Font<</F1 4 0 R>>>>/Contents 5 0 R>>",
           "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
           f"<</Length {len(content)}>>\nstream\n{content}\nendstream"]
data = b"%PDF-1.4\n"
xref = "xref\n0 6\n0000000000 65535 f \n"
for i, obj in enumerate(objects, 1):
    xref += f"{len(data):010} 00000 n \n"
    data += f"{i} 0 obj\n{obj}\nendobj\n".encode()
data += f"{xref}trailer\n<</Root 1 0 R/Size 6>>\nstartxref\n{len(data)}\n%%EOF\n".encode()
Path("fixtures/HS-1042-order.pdf").write_bytes(data)
