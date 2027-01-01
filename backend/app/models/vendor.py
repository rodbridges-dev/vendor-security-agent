from dataclasses import dataclass

from pydantic import BaseModel


class VendorCreate(BaseModel):
    name: str


class VendorResponse(BaseModel):
    id: str
    name: str


@dataclass
class Vendor:
    id: str
    name: str
