import httpx

from flask import current_app

# Create a list of partner names.
PARTNERS = ["nutrition", "price", "wine"]


def make_client():
    """Returns an httpx.Client whose base_url comes from current_app.config"""
    return httpx.Client(base_url=current_app.config["PARTNER_URL"])

def get_details(recipe_id):
    """Opens one client using make_client(), calls /<name>/<recipe_id> for each partner in turn, and returns one dictionary: {"nutrition": {"calories": 301}, "price": {"total": 5.5}, "wine": {"pairing": "Riesling"}}"""
    with make_client() as client:
        details = {}
        for partner in PARTNERS:
            response = client.get(f"/{partner}/{recipe_id}")
            if response.status_code == 200:
                details[partner] = response.json()
            else:
                details[partner] = {"error": f"Partner {partner} returned status code {response.status_code}"}
        return details