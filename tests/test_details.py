import httpx
import pytest

from app.services import partner_service


@pytest.fixture()
def partners(monkeypatch):
    """Replace the partner API with canned answers."""
    def answer(request):
        name = request.url.path.split("/")[1]
        return httpx.Response(200, json={"from": name})

    monkeypatch.setattr(
        partner_service, "make_client",
        lambda: httpx.Client(base_url="http://test", transport=httpx.MockTransport(answer)),
    )

def test_details_combine_both_sources(client, partners):
    """Check the the details endpoint combines the recipe and partner data."""
    # Get recipe 1 details
    response = client.get("/recipes/1/details").json
    # assert that the title is "Shakshuka", and that nutrition, price, and wine each came from the right partner.
    assert response["title"] == "Shakshuka"
    assert response["nutrition"] == {"from": "nutrition"}
    assert response["price"] == {"from": "price"}
    assert response["wine"] == {"from": "wine"}

def test_private_recipes_are_not_sent_out(client, partners):
    """Check that private recipes return 404."""
    # Get recipe 3 details
    response = client.get("/recipes/3/details")
    # assert that the response is a 404
    assert response.status_code == 404
