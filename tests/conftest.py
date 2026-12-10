import sys
from pathlib import Path

# The agent tests reuse request helpers defined next to the API tests.
sys.path.insert(0, str(Path(__file__).parent / "api"))
