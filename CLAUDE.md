# Notes for Claude

## Git
- Always commit and push straight to `main`. Don't use feature branches or
  open pull requests unless asked.
- Run `make test` (and `make` if a ROM is present) before pushing; don't push
  if either fails.

## Project rules
- The repo is CC0, so it must contain only original work. Never commit the
  ROM, anything in `build/`, CHR/graphics, or byte runs copied from the game.
  See CONTRIBUTING.md.
- Don't edit generated `build/prg.s`. Change `annotations/*.txt` instead, and
  only name things you've verified by reading the code.
