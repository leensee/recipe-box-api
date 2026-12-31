from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from app.extensions import cache, db
from app.models_orm import Review

class AlreadyReviewed(Exception):
    pass

def validate_review(data):
    """Validates required input types and values for creating a review."""
    if not isinstance(data, dict):
        return "A JSON body is required."
    stars = data.get("stars")
    if type(stars) is not int or not (1 <= stars <= 5):
        return "Stars must be a whole number between 1 and 5."
    if not isinstance(data.get("comment", ""), str):
        return "Comment must be a string."
    return None

def review_to_dict(review):
    """Converts a Review ORM object to a dictionary."""
    return {
        "id": review.id,
        "stars": review.stars,
        "comment": review.comment,
        "user": review.user.username,
    }

@cache.memoize()
def review_summary(recipe_id):
    """Returns a summary of reviews for a recipe."""
    rows = (
        Review.query.options(selectinload(Review.user)) # pyright: ignore
        .filter_by(recipe_id=recipe_id)
        .order_by(Review.id)
        .all()
    )
    average = round(sum(r.stars for r in rows) / len(rows), 1) if rows else None
    return {
        "average": average,
        "count": len(rows),
        "reviews": [review_to_dict(r) for r in rows],
    }

def add_review(recipe_id, user_id, data):
    """Adds a review for a recipe by a user."""
    review = Review(
        recipe_id=recipe_id, # pyright: ignore
        user_id=user_id, # pyright: ignore
        stars=data["stars"], # pyright: ignore
        comment=data.get("comment", ""), # pyright: ignore
    )
    db.session.add(review)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise AlreadyReviewed()
    cache.delete_memoized(review_summary, recipe_id)
    return review
