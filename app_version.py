"""Single release version for all build and runtime metadata."""
VERSION = "3.8.0"
BUILD_CHANNEL = "Develop RC6"
FILE_VERSION = tuple(int(p) for p in (VERSION.split(".") + ["0"] * 4)[:4])
