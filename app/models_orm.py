from app.extensions import db

class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.Text, nullable=False, unique=True)
    email = db.Column(db.Text, nullable=False, unique=True)
    password_hash = db.Column(db.Text, nullable=False)
    role = db.Column(db.Text, nullable=False, default="user")
    recipes = db.relationship("Recipe", back_populates="owner")

    
class Recipe(db.Model):
    __tablename__ = "recipes"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.Text, nullable=False, unique=True)
    ingredients = db.Column(db.Text, nullable=False)
    instructions = db.Column(db.Text, nullable=False, default="")
    is_public = db.Column(db.Integer, nullable=False, default=1)
    servings = db.Column(db.Integer, nullable=False, default=1, server_default="1")
    owner_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", name="fk_recipes_owner_id"),
        )
    owner = db.relationship("User", back_populates="recipes")
    reviews = db.relationship(
        "Review", back_populates="recipe", cascade="all, delete-orphan"
    )

class Review(db.Model):
    __tablename__ = "reviews"
    __table_args__ = (
        db.UniqueConstraint("recipe_id", "user_id", name="uq_reviews_recipe_user"),
        db.CheckConstraint("stars BETWEEN 1 AND 5", name="ck_reviews_stars"),
    )
    id = db.Column(db.Integer, primary_key=True)
    stars = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.Text, nullable=False, default="")
    recipe_id = db.Column(
        db.Integer, db.ForeignKey("recipes.id", name="fk_reviews_recipe_id"),
        nullable=False,
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", name="fk_reviews_user_id"),
        nullable=False,
    )

    recipe = db.relationship("Recipe", back_populates="reviews")
    user = db.relationship("User")