from abc import ABC, abstractmethod
from typing import List


class BaseScraper(ABC):
    """Abstract base class that every scraper must implement."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique identifier for this scraper (e.g. 'remoteok', 'adzuna')."""
        pass

    @abstractmethod
    def search(self, query: str, location: str, **kwargs) -> List[dict]:
        """Search for jobs matching query and location. Returns list of raw job dicts."""
        pass

    @property
    def requires_api_key(self) -> bool:
        """Whether this scraper needs an API key to function."""
        return False

    @property
    def is_enabled(self) -> bool:
        """Whether this scraper is currently enabled and ready to use."""
        return True
