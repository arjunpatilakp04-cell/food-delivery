from decimal import Decimal

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text

from app import auth
from app.database import engine

app = FastAPI(title="Food Delivery API")
app.include_router(auth.router)


class RestaurantIn(BaseModel):
    name: str = Field(min_length=1)
    address: str = Field(min_length=1)


class MenuItemIn(BaseModel):
    name: str = Field(min_length=1)
    price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    is_veg: bool


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/restaurants", status_code=201)
def add_restaurant(data: RestaurantIn, user: dict = Depends(auth.restaurant_user)):
    sql = text(
        "INSERT INTO restaurants (owner_id, name, address) "
        "VALUES (:owner_id, :name, :address) RETURNING *"
    )
    with engine.begin() as conn:
        params = {**data.model_dump(), "owner_id": user["id"]}
        return dict(conn.execute(sql, params).mappings().one())


@app.get("/restaurants")
def list_restaurants():
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT * FROM restaurants ORDER BY id"))
        return [dict(r) for r in rows.mappings()]


@app.post("/restaurants/{restaurant_id}/menu", status_code=201)
def add_menu_item(
    restaurant_id: int, data: MenuItemIn, user: dict = Depends(auth.restaurant_user)
):
    sql = text(
        "INSERT INTO menu_items (restaurant_id, name, price, is_veg) "
        "VALUES (:restaurant_id, :name, :price, :is_veg) RETURNING *"
    )
    owner_sql = text("SELECT owner_id FROM restaurants WHERE id = :id")
    with engine.begin() as conn:
        owner_id = conn.execute(owner_sql, {"id": restaurant_id}).scalar()
        if owner_id is None:
            raise HTTPException(404, "Restaurant not found")
        if owner_id != user["id"]:
            raise HTTPException(403, "This is not your restaurant")
        params = {**data.model_dump(), "restaurant_id": restaurant_id}
        return dict(conn.execute(sql, params).mappings().one())


@app.get("/restaurants/{restaurant_id}/menu")
def get_menu(restaurant_id: int):
    sql = text("SELECT * FROM menu_items WHERE restaurant_id = :id ORDER BY id")
    with engine.connect() as conn:
        rows = conn.execute(sql, {"id": restaurant_id})
        return [dict(r) for r in rows.mappings()]
