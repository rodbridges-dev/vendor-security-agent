from dataclasses import dataclass


@dataclass
class Investigation:
    id: str
    vendor_id: str
    investigation_type: str
    status: str
