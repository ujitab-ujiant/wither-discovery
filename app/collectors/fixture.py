from app.collectors.base import Collector
from app.core.discovery import load_sites


class FixtureCollector(Collector):
    name = "fixture"
    source_id = "aapanel:primary"
    source_type = "control_panel"

    def __init__(self, source):
        self.source = source

    def collect(self):
        return load_sites(self.source)
