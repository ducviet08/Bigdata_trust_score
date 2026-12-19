"""Sample worker resource use and record elapsed time by stage."""
from contextlib import contextmanager
from pathlib import Path
from threading import Event, Thread
from time import perf_counter


class RunMetrics:
    sample_interval = 0.25

    def __init__(self, folder=None):
        self.folder = folder
        self.stages = {}
        self.peak_rss = None
        self.peak_temp = 0 if folder is not None else None
        self.stop = Event()
        try:
            import psutil
            self.process = psutil.Process()
        except ImportError:
            self.process = None

    def sample(self):
        if self.process is not None:
            rss = self.process.memory_info().rss
            self.peak_rss = max(self.peak_rss or 0, rss)
        if self.folder is not None:
            size = 0
            for path in Path(self.folder).rglob("*"):
                try:
                    if path.is_file():
                        size += path.stat().st_size
                except FileNotFoundError:
                    continue
            self.peak_temp = max(self.peak_temp, size)

    def monitor(self):
        while not self.stop.wait(self.sample_interval):
            self.sample()

    def __enter__(self):
        self.sample()
        self.thread = Thread(target=self.monitor, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.stop.set()
        self.thread.join()
        self.sample()

    @contextmanager
    def stage(self, name):
        start = perf_counter()
        try:
            yield
        finally:
            self.stages[name] = round(perf_counter() - start, 6)

    def report(self):
        return dict(stage_seconds=self.stages, sampled_peak_rss_bytes=self.peak_rss,
                    sampled_peak_temp_bytes=self.peak_temp, sample_interval_seconds=self.sample_interval)
