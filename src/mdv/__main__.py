"""Lets `python -m mdv` work like the mdv command."""

import sys

from mdv.cli import main

sys.exit(main())
