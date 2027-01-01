from app.models.vendor import Vendor


class InMemoryVendorRepository:
    def __init__(self) -> None:
        self.vendors = {}

    def create(self, vendor: Vendor) -> Vendor:
        self.vendors[vendor.id] = vendor

        return vendor

    def get(self, vendor_id: str) -> Vendor | None:
        return self.vendors.get(vendor_id)
