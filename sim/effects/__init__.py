"""Card effect registry. Importing this package registers every implemented card."""
from .base import REGISTRY  # noqa: F401
from . import red, green, yellow, purple, blue, black, pure  # noqa: F401  (registration side effects)
