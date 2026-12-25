"""ORM model exports so Alembic and metadata.create_all see all 19 tables."""

from app.models.agent import AuditLog, Conversation, Message
from app.models.catalog import (
    DietaryClassification,
    Dish,
    DishAllergen,
    Restaurant,
)
from app.models.commerce import (
    Cart,
    CartItem,
    Order,
    OrderConfirmation,
    OrderItem,
    OrderStatusHistory,
)
from app.models.group_order import GroupOrder, GroupOrderItem
from app.models.user import Address, Preference, Profile, User

__all__ = [
    "User",
    "Profile",
    "Address",
    "Preference",
    "Restaurant",
    "Dish",
    "DishAllergen",
    "DietaryClassification",
    "Cart",
    "CartItem",
    "OrderConfirmation",
    "Order",
    "OrderItem",
    "OrderStatusHistory",
    "Conversation",
    "Message",
    "AuditLog",
    "GroupOrder",
    "GroupOrderItem",
]
