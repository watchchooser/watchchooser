import pytest


@pytest.fixture(autouse=True)
def _fresh_store_cache():
    """scraper caches each store's product list for a run; tests must not share it."""
    import scraper
    scraper._FEEDS.clear()
    yield
    scraper._FEEDS.clear()
