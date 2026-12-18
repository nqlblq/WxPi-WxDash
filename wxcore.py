"""Small, bounded data structures; no Raspberry Pi-specific imports."""
from array import array
import math

NAMES = ("temp_c", "humidity", "pressure_hpa", "gas_kohm", "die_temp_c")
LIVE_HEADER = "age_s," + ",".join(NAMES) + "\n"
ARCHIVE_HEADER = "unix_utc,sample_count," + ",".join(
    "%s_%s" % (name, stat)
    for name in NAMES for stat in ("count", "avg", "min", "max")
) + "\n"

def valid(v):
    return v is not None and math.isfinite(v)

def fmt(v):
    return "%.2f" % v if valid(v) else ""

class Ring:
    """Fixed-size numeric storage (24 bytes/record plus modest overhead)."""
    def __init__(self, capacity):
        self.capacity = capacity
        self.cursor = 0
        self.length = 0
        self.times = array("I", [0] * capacity)
        self.values = [array("f", [0.0] * capacity) for _ in NAMES]

    def add(self, secs, readings):
        i = self.cursor
        self.times[i] = secs
        for a, v in zip(self.values, readings):
            a[i] = v if valid(v) else float("nan")
        self.cursor = (i + 1) % self.capacity
        self.length = min(self.length + 1, self.capacity)

    def rows(self, now, max_age=21600):
        for k in range(self.length):
            i = (self.cursor - self.length + k) % self.capacity
            age = max(0, now - self.times[i])
            if age <= max_age:
                yield str(age) + "," + ",".join(fmt(a[i]) for a in self.values) + "\n"

class Bucket:
    """Online aggregate of one five-minute UTC period."""
    def __init__(self, start):
        self.start = start
        self.samples = 0
        self.count = [0] * len(NAMES)
        self.total = [0.0] * len(NAMES)
        self.low = [None] * len(NAMES)
        self.high = [None] * len(NAMES)

    def add(self, readings):
        self.samples += 1
        for i, v in enumerate(readings):
            if valid(v):
                self.count[i] += 1
                self.total[i] += v
                self.low[i] = v if self.low[i] is None else min(self.low[i], v)
                self.high[i] = v if self.high[i] is None else max(self.high[i], v)

    def row(self):
        fields = [str(self.start), str(self.samples)]
        for i, n in enumerate(self.count):
            fields.extend([str(n), fmt(self.total[i] / n if n else None),
                           fmt(self.low[i]), fmt(self.high[i])])
        return ",".join(fields) + "\n"
