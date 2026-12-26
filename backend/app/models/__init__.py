"""All Twiggy Genie database models.

Importing this package registers every model on the shared
``Base.metadata`` so Alembic and the application see the full schema.
"""

from app.models.base import Base

# Import every model module so its tables are registered on Base.metadata.
from app.models.user import (
    User,
    UserAccessToken,
    UserAddress,
    UserFoodProfile,
    UserAllergy,
    UserDietaryRestriction,
    UserFoodPreference,
    UserAvoidedIngredient,
    RecommendationFeedback,
)
from app.models.restaurant import Restaurant
from app.models.dish import Dish
from app.models.food_intelligence import (
    Allergen,
    DishAllergen,
    DishCategory,
    DishCategoryMapping,
    DishEquivalenceGroup,
    DishEquivalenceMember,
    DishRating,
)
from app.models.commerce import (
    Cart,
    CartItem,
    CheckoutConfirmation,
    Order,
    OrderItem,
    OrderStatusHistory,
    OrderConfirmation,
)
from app.models.food_provenance import (
    DataSource,
    RestaurantProvenance,
    DishProvenance,
)
from app.models.food_events import FoodEvent
from app.models.analytics import DishStatsDaily

__all__ = [
    # Base
    "Base",
    # User and authentication
    "User",
    "UserAccessToken",
    "UserAddress",
    # Personal food intelligence
    "UserFoodProfile",
    "UserAllergy",
    "UserDietaryRestriction",
    "UserFoodPreference",
    "UserAvoidedIngredient",
    "RecommendationFeedback",
    # Restaurant
    "Restaurant",
    # Dish
    "Dish",
    # Food intelligence
    "Allergen",
    "DishAllergen",
    "DishCategory",
    "DishCategoryMapping",
    "DishEquivalenceGroup",
    "DishEquivalenceMember",
    "DishRating",
    # Commerce
    "Cart",
    "CartItem",
    "CheckoutConfirmation",
    "Order",
    "OrderItem",
    "OrderStatusHistory",
    "OrderConfirmation",
    # Provenance
    "DataSource",
    "RestaurantProvenance",
    "DishProvenance",
    # Events and analytics
    "FoodEvent",
    "DishStatsDaily",
]
