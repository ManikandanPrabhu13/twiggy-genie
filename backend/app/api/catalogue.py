from fastapi import APIRouter, HTTPException, Query
from app.schemas.intelligence import (
    ComparisonResponse,
    RecommendationRequest,
    RecommendationResponse,
)
from app.services import intelligence

from app.services import catalogue

router = APIRouter(prefix="/api", tags=["catalogue"])


@router.get("/intelligence/restaurants/rankings")
async def restaurant_rankings(city: str | None = None, cuisine: str | None = None,
                              price_band: int | None = Query(default=None, ge=1, le=3),
                              limit: int = Query(default=10, ge=1, le=50)):
    return {"items": intelligence.rank_restaurants(city=city, cuisine=cuisine,
            price_band=price_band, limit=limit), "metric": "catalogue_rating",
            "unavailable_metrics": ["popularity", "revenue", "trending"], "source": "synthetic_dataset"}


@router.get("/restaurants/{restaurant_id}/top-dishes")
async def restaurant_top_dishes(restaurant_id: str, limit: int = Query(default=10, ge=1, le=50),
                                veg_type: str | None = Query(default=None, pattern="^(veg|egg|nonveg)$"),
                                cuisine: str | None = None,
                                max_spice: int | None = Query(default=None, ge=0, le=5)):
    if catalogue.get_restaurant(restaurant_id) is None:
        raise HTTPException(404, "Restaurant not found")
    return {"items": intelligence.top_dishes(restaurant_id, limit=limit, veg_type=veg_type,
            cuisine=cuisine, max_spice=max_spice), "metric": "catalogue_rating",
            "unavailable_metrics": ["popularity", "trending"], "source": "synthetic_dataset"}


@router.get("/intelligence/dishes/{dish_id}/compare", response_model=ComparisonResponse)
async def compare_dish(dish_id: str, limit: int = Query(default=10, ge=1, le=30)):
    result = intelligence.compare_dish(dish_id, limit=limit)
    if result is None:
        raise HTTPException(404, "Dish not found")
    return result


@router.post("/recommendations", response_model=RecommendationResponse)
async def recommendations(request: RecommendationRequest):
    if request.min_budget is not None and request.max_budget is not None and request.min_budget > request.max_budget:
        raise HTTPException(422, "min_budget must not exceed max_budget")
    return intelligence.recommend(request)


@router.get("/restaurants")
async def restaurants(q: str | None = None, city: str | None = None,
                cuisine: str | None = None,
                price_band: int | None = Query(default=None, ge=1, le=3),
                offset: int = Query(default=0, ge=0), limit: int = Query(default=20, ge=1, le=100)):
    return {"items": catalogue.search_restaurants(q=q, city=city, cuisine=cuisine,
            price_band=price_band, offset=offset, limit=limit), "source": "synthetic_dataset"}


@router.get("/restaurants/{restaurant_id}")
async def restaurant(restaurant_id: str):
    row = catalogue.get_restaurant(restaurant_id)
    if row is None:
        raise HTTPException(404, "Restaurant not found")
    return row


@router.get("/restaurants/{restaurant_id}/menu")
async def menu(restaurant_id: str, offset: int = Query(default=0, ge=0), limit: int = Query(default=50, ge=1, le=100)):
    if catalogue.get_restaurant(restaurant_id) is None:
        raise HTTPException(404, "Restaurant not found")
    return {"items": catalogue.search_dishes(restaurant_id=restaurant_id, offset=offset, limit=limit),
            "source": "synthetic_dataset"}


@router.get("/dishes")
async def dishes(q: str | None = None, restaurant_id: str | None = None,
           veg_type: str | None = Query(default=None, pattern="^(veg|egg|nonveg)$"),
           min_spice: int | None = Query(default=None, ge=0, le=5),
           max_spice: int | None = Query(default=None, ge=0, le=5),
           min_price: float | None = Query(default=None, ge=0),
           max_price: float | None = Query(default=None, ge=0),
           offset: int = Query(default=0, ge=0), limit: int = Query(default=20, ge=1, le=100)):
    if min_spice is not None and max_spice is not None and min_spice > max_spice:
        raise HTTPException(422, "min_spice must not exceed max_spice")
    return {"items": catalogue.search_dishes(q=q, restaurant_id=restaurant_id,
            veg_type=veg_type, min_spice=min_spice, max_spice=max_spice,
            min_price=min_price, max_price=max_price, offset=offset, limit=limit),
            "source": "synthetic_dataset"}


@router.get("/dishes/{dish_id}")
async def dish(dish_id: str):
    row = catalogue.get_dish(dish_id)
    if row is None:
        raise HTTPException(404, "Dish not found")
    return row
