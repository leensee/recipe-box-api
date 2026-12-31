import click
from app.extensions import db
from app.models_orm import Recipe

SEED = [
            {
                "title": "Shakshuka",
                "ingredients": "eggs, tomatoes, peppers, onion, cumin, paprika",
                "instructions": "Simmer the sauce, crack in the eggs, cover until just set."
            },
            {
                "title": "Overnight oats",
                "ingredients": "rolled oats, milk, yogurt, chia seeds, honey",
                "instructions": "Stir everything together and refrigerate overnight."
            },
            {
                "title": "Secret family hot sauce",
                "ingredients": "habaneros, garlic, vinegar, a secret ingredient",
                "instructions": "If we wrote it down here, it wouldn't be a secret.",
                "is_public": 0
            }
        ]

def seed_recipes():
    """Seed the database with initial recipes if none exist."""
    if not Recipe.query.first():
        for recipe in SEED:
            db.session.add(Recipe(**recipe))
        db.session.commit()
        return len(SEED)
    return 0

@click.command("seed")
def seed_command():
    """Click command to seed the database."""
    seeded = seed_recipes()
    click.echo(f"Seeded {seeded} recipes into the database.")