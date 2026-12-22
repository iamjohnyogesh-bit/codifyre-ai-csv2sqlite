"""Build the sample CSVs the README uses. Run it once, then load them."""

from __future__ import annotations

import os

HERE = os.path.dirname(os.path.abspath(__file__))

CLAIMS = """claim_id,payer,service_date,billed,paid,denied
C-1001,Aetna,2026-11-20,4800.00,3840.00,0
C-1002,Medicare,2026-01-15,1250.50,,1
C-1003,Cigna,2026-09-25,980.00,980.00,0
C-1004,Aetna,2025-09-01,320.00,,1
C-1005,Medicare,2026-11-02,2100.00,1680.00,0
"""

PAYERS = """payer,filing_days,basis
Aetna,120,calendar
Medicare,365,calendar
Cigna,90,calendar
"""


def main() -> int:
    for name, text in (("claims.csv", CLAIMS), ("payers.csv", PAYERS)):
        path = os.path.join(HERE, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
