from typing import Protocol

from app.models.vendor import Vendor


class VendorRepository(Protocol):
    def create(self, vendor: Vendor) -> Vendor: ...

    def get(self, vendor_id: str) -> Vendor | None: ...
