from pydantic import BaseModel, Field


class CartCreate(BaseModel):
    restaurant_id: str


class CartItemInput(BaseModel):
    dish_id: str
    quantity: int = Field(ge=1, le=50)


class QuantityInput(BaseModel):
    quantity: int = Field(ge=1, le=50)


class ConfirmInput(BaseModel):
    idempotency_key: str = Field(min_length=8, max_length=100)
    explicit_confirmation: bool
    address_id: int = Field(ge=1)
