"""Official MCP SDK server exposing the shared Twiggy Genie commerce services."""

from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import HTTPException
from mcp.server.fastmcp import FastMCP
from pydantic import Field

from app.core.database import SessionLocal
from app.mcp.auth import current_mcp_user_id
from app.models.entities import DietaryPreference, User
from app.services.commerce import cart as cart_service
from app.services.commerce.catalog import get_menu as get_menu_service
from app.services.commerce.catalog import search_restaurants as search_restaurants_service
from app.services.constraints.dietary import (
    allowed_dietary_classifications,
    dish_safety_issue,
)
from app.services.orders.service import cancel_order as cancel_order_service
from app.services.orders.service import (
    create_order_preview,
    get_order,
    order_response,
)
from app.services.orders.service import place_order as place_order_service

mcp = FastMCP(
    "Twiggy Genie Commerce",
    instructions="Authenticated restaurant discovery and order management. Each request must include the user's Bearer JWT.",
    streamable_http_path="/",
    stateless_http=True,
    json_response=True,
)


def _error_code(exc: HTTPException) -> str:
    detail = str(exc.detail).casefold()
    if exc.status_code == 401:
        return "unauthorized"
    if exc.status_code == 404:
        return "not_found"
    if exc.status_code == 410:
        return "confirmation_expired"
    if "allergen restriction" in detail:
        return "allergen_restriction"
    if "allergen information unknown" in detail:
        return "allergen_information_unknown"
    if "dietary restriction" in detail:
        return "dietary_restriction"
    if "already been used" in detail:
        return "confirmation_reused"
    if "empty" in detail:
        return "empty_cart"
    if "quantity" in detail:
        return "invalid_quantity"
    if "closed restaurant" in detail:
        return "restaurant_closed"
    if "cancel" in detail or "delivery state" in detail:
        return "invalid_order_status"
    if "changed after preview" in detail:
        return "cart_changed"
    if "budget exceeded" in detail:
        return "budget_exceeded"
    if exc.status_code == 422:
        return "invalid_arguments"
    if exc.status_code == 409:
        return "order_conflict"
    return "request_failed"


def _tool_error(code: str, message: str) -> dict[str, dict[str, str]]:
    return {"error": {"code": code, "message": message}}


def _authenticated_call(operation):
    user_id = current_mcp_user_id.get()
    if user_id is None:
        return _tool_error("unauthorized", "A valid Bearer access token is required.")
    try:
        with SessionLocal() as db:
            user = db.get(User, user_id)
            if user is None or not user.is_active:
                return _tool_error("unauthorized", "The authenticated user is unavailable.")
            return operation(db, user)
    except HTTPException as exc:
        return _tool_error(_error_code(exc), str(exc.detail))
    except Exception:  # noqa: BLE001 - keep internal failures and tracebacks out of tool responses.
        # Tool clients receive a stable error without backend details or tracebacks.
        return _tool_error("internal_error", "The requested operation could not be completed.")


@mcp.tool(description="Search restaurants by city, cuisine, minimum rating, and price band. Results are paginated and include availability and key restaurant details.")
def search_restaurants(
    city: Annotated[str | None, Field(description="Optional city name to match.")] = None,
    cuisine: Annotated[str | None, Field(description="Optional cuisine text to match.")] = None,
    min_rating: Annotated[float | None, Field(ge=0, le=5, description="Minimum restaurant rating from 0 to 5.")] = None,
    price_band: Annotated[int | None, Field(ge=1, le=3, description="Optional price band: 1 budget, 2 moderate, or 3 premium.")] = None,
    is_open: Annotated[bool | None, Field(description="When provided, return only open or closed restaurants.")] = None,
    page: Annotated[int, Field(ge=1, description="One-based result page.")] = 1,
    page_size: Annotated[int, Field(ge=1, le=50, description="Maximum results to return.")] = 10,
) -> dict[str, Any]:
    """Find matching restaurants without exposing user or account data."""
    return _authenticated_call(
        lambda db, _: search_restaurants_service(
            db, city=city, cuisine=cuisine, min_rating=min_rating, price_band=price_band,
            is_open=is_open, page=page, page_size=page_size
        ).model_dump(mode="json")
    )


@mcp.tool(description="Retrieve a restaurant's menu, optionally filtered to a supported dietary preference. Jain results include only veg dishes marked Jain friendly.")
def get_menu(
    restaurant_id: Annotated[str, Field(min_length=1, max_length=8, description="Original restaurant ID, such as R001.")],
    dietary_preference: Annotated[
        Literal["veg", "jain", "eggetarian", "nonveg"] | None,
        Field(description="Optional dietary filter; supported values are veg, jain, eggetarian, and nonveg."),
    ] = None,
) -> dict[str, Any]:
    """Return a menu from the shared catalog service."""
    def operation(db, user):
        profile = user.profile
        if profile is None:
            return _tool_error("profile_unavailable", "The user profile is unavailable.")
        selected = profile.dietary_preference
        if dietary_preference is not None:
            requested = DietaryPreference(dietary_preference)
            if profile.dietary_preference != DietaryPreference.JAIN and allowed_dietary_classifications(
                requested
            ).issubset(allowed_dietary_classifications(profile.dietary_preference)):
                selected = requested
        menu = get_menu_service(db, restaurant_id, selected.value).model_dump(mode="json")
        menu["dishes"] = [
            dish
            for dish in menu["dishes"]
            if dish_safety_issue(
                profile,
                dish["dietary_classification"],
                dish["jain_friendly"],
                dish.get("allergens"),
            )
            is None
        ]
        menu["total"] = len(menu["dishes"])
        return menu

    return _authenticated_call(operation)


@mcp.tool(description="Add a dish and positive quantity to the authenticated user's cart. Existing dish quantities are incremented. Profile dietary and allergen constraints are enforced by the shared cart service.")
def add_to_cart(
    dish_id: Annotated[str, Field(min_length=1, max_length=8, description="Original dish ID, such as D0001.")],
    quantity: Annotated[int, Field(description="Positive quantity to add; maximum cart quantity per dish is 99.")],
    set_quantity: Annotated[bool, Field(description="Set the dish quantity to this value instead of incrementing it.")] = False,
    replace_dish_id: Annotated[
        str | None,
        Field(description="Optional dish currently in the cart to replace with dish_id."),
    ] = None,
) -> dict[str, Any]:
    """Add a catalog dish to the current user's cart."""
    return _authenticated_call(
        lambda db, user: cart_service.add_item(
            db,
            user.id,
            dish_id,
            quantity,
            budget_limit=user.profile.default_budget_inr if user.profile else None,
            set_quantity=set_quantity,
            replace_dish_id=replace_dish_id,
        ).model_dump(mode="json")
    )


@mcp.tool(description="View the authenticated user's current cart, including dish details, quantities, subtotals, and the computed total.")
def view_cart() -> dict[str, Any]:
    """Read only the caller's cart."""
    return _authenticated_call(lambda db, user: cart_service.get_cart(db, user.id).model_dump(mode="json"))


@mcp.tool(description="Create a short-lived order preview for the authenticated user's current cart. Returns a confirmation ID but does not place an order.")
def preview_order() -> dict[str, Any]:
    """Preview the current cart using the shared order service."""
    return _authenticated_call(lambda db, user: create_order_preview(db, user).model_dump(mode="json"))


@mcp.tool(description="Place an order only with the unexpired, single-use confirmation ID returned by preview_order. The backend verifies ownership and the unchanged cart snapshot.")
def place_order(
    confirmation_id: Annotated[str, Field(min_length=20, max_length=200, description="Opaque confirmation ID returned by preview_order.")],
) -> dict[str, Any]:
    """Place an order through the shared confirmation-enforcing service."""
    return _authenticated_call(
        lambda db, user: order_response(place_order_service(db, user, confirmation_id)).model_dump(mode="json")
    )


@mcp.tool(description="Track one order belonging to the authenticated user, including item snapshots, total, timestamps, delivery address, current state, and status history.")
def track_order(
    order_id: Annotated[UUID, Field(description="UUID of the order to track.")],
) -> dict[str, Any]:
    """Return an ownership-scoped order."""
    return _authenticated_call(lambda db, user: order_response(get_order(db, user.id, order_id)).model_dump(mode="json"))


@mcp.tool(description="Cancel an order belonging to the authenticated user when its current lifecycle state permits cancellation.")
def cancel_order(
    order_id: Annotated[UUID, Field(description="UUID of the order to cancel.")],
) -> dict[str, Any]:
    """Cancel through the shared order lifecycle service."""
    return _authenticated_call(lambda db, user: cancel_order_service(db, user.id, order_id).model_dump(mode="json"))
