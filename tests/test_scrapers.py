"""Unit tests for all 5 US retailer scrapers."""

from __future__ import annotations

from unittest.mock import MagicMock

from laptop_tracker.models import TrackedLaptop, TrackerSettings
from laptop_tracker.scrapers import get_scraper
from laptop_tracker.scrapers.bestbuy import BestBuyScraper


SETTINGS = TrackerSettings()


def _laptop(retailer: str, url: str = "https://example.com/item", sku: str | None = None) -> TrackedLaptop:
    return TrackedLaptop(
        id=f"test-{retailer}",
        name="Test Laptop",
        retailer=retailer,
        url=url,
        target_price=1000.0,
        sku=sku,
    )


def test_bestbuy_html_scraper():
    html = """
    <html><head><title>MacBook Air 15</title></head>
    <body>
      <div data-testid="customer-price"><span>$1,249.00</span></div>
      <button class="add-to-cart-button" data-button-state="ADD_TO_CART">Add to Cart</button>
    </body></html>
    """
    scraper = get_scraper("bestbuy", SETTINGS)
    res = scraper.parse_html(html, _laptop("bestbuy"))
    assert res.ok
    assert res.price == 1249.00
    assert res.in_stock is True


def test_bestbuy_api_scraper():
    mock_session = MagicMock()
    mock_resp = MagicMock()
    mock_resp.json.return_value = {
        "sku": 6602767,
        "name": "Apple MacBook Air 15",
        "salePrice": 1199.99,
        "regularPrice": 1499.00,
        "onlineAvailability": True,
        "inStoreAvailability": True,
    }
    mock_session.get.return_value = mock_resp

    scraper = BestBuyScraper(SETTINGS, session=mock_session, api_key="test-key")
    res = scraper.scrape(_laptop("bestbuy", sku="6602767"))
    assert res.ok
    assert res.price == 1199.99
    assert res.in_stock is True
    assert res.source == "bestbuy_api"


def test_amazon_html_scraper():
    html = """
    <html><body>
      <span id="productTitle">Apple MacBook Pro 14 M4</span>
      <div id="corePriceDisplay_desktop_feature_div">
        <span class="a-price"><span class="a-offscreen">$1,399.00</span></span>
      </div>
      <div id="availability"><span>In Stock</span></div>
    </body></html>
    """
    scraper = get_scraper("amazon", SETTINGS)
    res = scraper.parse_html(html, _laptop("amazon"))
    assert res.ok
    assert res.price == 1399.00
    assert res.in_stock is True
    assert res.title == "Apple MacBook Pro 14 M4"


def test_bhphoto_json_ld_scraper():
    html = """
    <html><head>
      <script type="application/ld+json">
        {
          "@type": "Product",
          "name": "Lenovo Legion Slim 5",
          "offers": {
            "@type": "Offer",
            "price": "1349.00",
            "availability": "https://schema.org/InStock"
          }
        }
      </script>
    </head><body></body></html>
    """
    scraper = get_scraper("bhphoto", SETTINGS)
    res = scraper.parse_html(html, _laptop("bhphoto"))
    assert res.ok
    assert res.price == 1349.00
    assert res.in_stock is True


def test_newegg_html_scraper():
    html = """
    <html><body>
      <h1 class="product-title">Acer Predator Helios Neo 16</h1>
      <div class="price-current">$<strong>1,049</strong><sup>.99</sup></div>
      <div class="product-inventory">In stock.</div>
    </body></html>
    """
    scraper = get_scraper("newegg", SETTINGS)
    res = scraper.parse_html(html, _laptop("newegg"))
    assert res.ok
    assert res.price == 1049.99
    assert res.in_stock is True


def test_microcenter_html_scraper():
    html = """
    <html><body>
      <h1><span data-name="HP Victus 15.6">HP Victus 15.6</span></h1>
      <span id="pricing" data-price="679.99">$679.99</span>
      <div class="inventoryCnt">Out of Stock</div>
    </body></html>
    """
    scraper = get_scraper("microcenter", SETTINGS)
    res = scraper.parse_html(html, _laptop("microcenter"))
    assert res.ok
    assert res.price == 679.99
    assert res.in_stock is False
