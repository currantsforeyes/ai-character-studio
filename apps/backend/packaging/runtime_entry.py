"""PyInstaller script entrypoint for the Character Studio runtime bundle."""

from character_studio_backend.packaged_runtime import main


if __name__ == "__main__":
    raise SystemExit(main())
