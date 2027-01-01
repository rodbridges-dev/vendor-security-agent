from uuid import uuid4

from fastapi import HTTPException

from app.models.vendor import Vendor, VendorCreate, VendorResponse
from app.repositories.vendor import VendorRepository


class VendorService:
    def __init__(self, vendor_repository: VendorRepository) -> None:
        self.vendor_repository = vendor_repository

    def create_vendor(self, vendor: VendorCreate) -> VendorResponse:

        new_vendor = self.vendor_repository.create(
            Vendor(id=str(uuid4()), name=vendor.name)
        )

        return VendorResponse(
            id=new_vendor.id,
            name=new_vendor.name,
        )

    def get_vendor(self, vendor_id: str) -> VendorResponse:

        retrieved_vendor = self.vendor_repository.get(vendor_id)

        if retrieved_vendor is None:
            raise HTTPException(status_code=404, detail="Vendor not found")

        return VendorResponse(
            id=retrieved_vendor.id,
            name=retrieved_vendor.name,
        )
