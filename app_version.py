"""Single release version for all build and runtime metadata."""
VERSION = "3.9.0"
BUILD_CHANNEL = "Reliability test"
FILE_VERSION = tuple(int(p) for p in (VERSION.split(".") + ["0"] * 4)[:4])
