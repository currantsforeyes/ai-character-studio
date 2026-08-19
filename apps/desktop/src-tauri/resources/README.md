# Packaged runtime resources

Release builds expect the frozen backend and worker under:

resources/character-studio-runtime/character-studio-runtime.exe

The generated runtime directory is intentionally ignored by Git. Stage it with
scripts/build-windows-desktop.ps1; development builds continue to launch the
project virtual environment unless CHARACTER_STUDIO_RUNTIME_EXECUTABLE points
to an explicit frozen runtime.
