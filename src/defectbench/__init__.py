"""DefectBench: a cross-benchmark corpus of confirmed defects in AI benchmarks."""
from .schema import (  # noqa: F401
    CLASSES,
    DIRECTIONS,
    GOLD_TIERS,
    SCHEMA_VERSION,
    TIERS,
    DefectRecord,
    SchemaError,
    read_defects,
    read_jsonl,
    write_jsonl,
)

__version__ = "0.1.0"
