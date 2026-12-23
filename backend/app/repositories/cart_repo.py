"""Cart persistence repository with row-locking helper for Postgres."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.commerce import Cart, CartItem


class CartRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_cart(self, user_id: str) -> Cart | None:
        return self.db.scalar(select(Cart).where(Cart.user_id == user_id))

    def get_or_create_cart(self, user_id: str, *, for_update: bool = False) -> Cart:
        stmt = select(Cart).where(Cart.user_id == user_id)
        if for_update:
            stmt = stmt.with_for_update()
        cart = self.db.scalar(stmt)
        if cart is None:
            cart = Cart(user_id=user_id, version=1)
            self.db.add(cart)
            self.db.flush()
        return cart

    def get_items(self, cart_id: str) -> list[CartItem]:
        return list(
            self.db.scalars(
                select(CartItem)
                .where(CartItem.cart_id == cart_id)
                .order_by(CartItem.added_at.asc(), CartItem.id.asc())
            ).all()
        )

    def get_item_by_dish(self, cart_id: str, dish_id: str) -> CartItem | None:
        return self.db.scalar(
            select(CartItem).where(CartItem.cart_id == cart_id, CartItem.dish_id == dish_id)
        )

    def clear_items(self, cart: Cart) -> None:
        for item in self.get_items(cart.id):
            self.db.delete(item)
        cart.restaurant_id = None
        cart.version += 1
        self.db.flush()
