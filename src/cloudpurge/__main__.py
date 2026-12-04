"""Allow python -m cloudpurge to run the CLI."""

from .cli import main

raise SystemExit(main())
