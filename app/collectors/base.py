from abc import ABC, abstractmethod


class Collector(ABC):
    """Standard interface for discovery data sources."""

    name = "base"
    source_id = "unknown:primary"
    source_type = "unknown"

    @abstractmethod
    def collect(self):
        raise NotImplementedError

    def health(self):
        return {
            "collector": self.name,
            "available": True,
        }
