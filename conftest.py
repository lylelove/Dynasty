"""Keep explicit legacy simulation/screenshot CLIs out of pytest imports."""

collect_ignore = [
    "test_run.py",
    "tools/test_flavor4.py",
    "tools/test_flavor5.py",
]
