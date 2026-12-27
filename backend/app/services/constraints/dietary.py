"""Shared user dietary and allergen checks for cart and order workflows."""

from fastapi import HTTPException, status

from app.models.entities import DietaryPreference, Dish, UserProfile


def allowed_dietary_classifications(preference: DietaryPreference) -> set[DietaryPreference]:
    return {
        DietaryPreference.VEG: {DietaryPreference.VEG},
        DietaryPreference.JAIN: {DietaryPreference.VEG},
        DietaryPreference.EGGETARIAN: {DietaryPreference.VEG, DietaryPreference.EGGETARIAN},
        DietaryPreference.NONVEG: set(DietaryPreference),
    }[preference]


def dish_safety_issue(
    profile: UserProfile,
    classification: DietaryPreference | str,
    jain_friendly: bool,
    allergens: list[str] | None,
) -> str | None:
    classification = DietaryPreference(classification)
    if classification not in allowed_dietary_classifications(profile.dietary_preference):
        return "Dietary restriction: dish is incompatible with the user profile"
    if profile.dietary_preference == DietaryPreference.JAIN and not jain_friendly:
        return "Dietary restriction: dish is not Jain friendly"
    restricted = {allergen.casefold() for allergen in profile.allergens}
    if restricted and not allergens:
        return "Allergen information unknown: dish cannot be confirmed safe for declared allergens"
    contained = {allergen.casefold() for allergen in allergens or []}
    if restricted & contained:
        return "Allergen restriction: dish contains an allergen declared in the user profile"
    return None


def validate_dish_for_profile(profile: UserProfile, dish: Dish) -> None:
    issue = dish_safety_issue(
        profile, dish.dietary_classification, dish.jain_friendly, dish.allergens
    )
    if issue is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=issue,
        )


def validate_cart_for_profile(profile: UserProfile, dishes: list[Dish]) -> None:
    for dish in dishes:
        validate_dish_for_profile(profile, dish)
