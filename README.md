# val-crosshair-cli

[![CI](https://github.com/Svonja06/val-crosshair-cli/actions/workflows/ci.yml/badge.svg)](https://github.com/Svonja06/val-crosshair-cli/actions/workflows/ci.yml)

Zero-dependency Python 3.11+ CLI to parse, validate, inspect, diff, preview, and store Valorant crosshair profile codes. Previews render in the terminal with ANSI/Unicode (ASCII fallback) and as standalone SVG files.

## Install

```bash
pipx install git+https://github.com/Svonja06/val-crosshair-cli.git
```

```bash
pip install git+https://github.com/Svonja06/val-crosshair-cli.git
```

From a local checkout:

```bash
pip install -e .
```

## Usage

Validate syntax, version, keys, hex colors, and numeric bounds:

```bash
val-crosshair validate "0;P;c;5;h;0;0l;4;0o;2;0a;1;0f;0;1b;0"
val-crosshair validate --json "0"
```

Inspect resolved settings (omitted keys take Valorant defaults):

```bash
val-crosshair inspect "0"
val-crosshair inspect --json "0;P;c;1;h;0;d;1;z;3;0b;0;1b;0"
```

Compare two codes by resolved Primary / ADS / Sniper settings. Key order in the raw string does not matter:

```bash
val-crosshair diff "0;P;c;5;h;0;0l;4" "0;P;0l;4;h;0;c;5"
val-crosshair diff --json "0" "0;P;c;5;1b;0"
```

Preview in the terminal, or write an SVG (`--bg dark|light|grid`):

```bash
val-crosshair preview "0;P;c;5;h;0;0l;4;0o;2;0a;1;0f;0;1b;0"
val-crosshair preview --no-color --preset classic
val-crosshair preview --preset pro-cyan --svg docs/sample_crosshair.svg --bg dark
```

Built-in presets: `classic`, `dot`, `pro-cyan`. The same codes are listed in [`examples/presets.txt`](examples/presets.txt).

## Profiles

Save named crosshair codes in a local JSON library, then reuse them from `preview` and `diff`:

```bash
val-crosshair profiles save default "0"
val-crosshair profiles save dot "0;P;h;0;d;1;z;3;a;1;0b;0;1b;0" --note "center dot"
val-crosshair profiles list
val-crosshair profiles show dot
val-crosshair profiles show dot --json
val-crosshair preview --no-color --profile dot
val-crosshair diff @default @dot
val-crosshair profiles export --format txt -o profiles.txt
val-crosshair profiles export --format json -o profiles.json
val-crosshair profiles import profiles.json
val-crosshair profiles remove default
```

`profiles save` validates the code first and refuses an existing name unless `--force` is set. `profiles import` uses the same overwrite rule. Text export is one `name<TAB>code` per line; JSON export uses the library format `{"version":1,"profiles":{...}}`.

The library file is:

- `$VAL_CROSSHAIR_HOME/profiles.json` when `VAL_CROSSHAIR_HOME` is set to a directory
- `$VAL_CROSSHAIR_HOME` when that variable points at a `.json` file
- otherwise `$XDG_DATA_HOME/val-crosshair/profiles.json`
- otherwise `~/.local/share/val-crosshair/profiles.json`
- on Windows, `%APPDATA%\val-crosshair\profiles.json`

Writes go to a temporary file in the same directory and are replaced atomically. A corrupt library file exits non-zero with a clear error.

## Sample preview

![Sample cyan crosshair](docs/sample_crosshair.svg)

## Development

```bash
pip install -e ".[dev]"
ruff check src tests
pytest
```

## License

MIT. See [LICENSE](LICENSE).
