# Contributing

Follow the [setup guide](docs/CODEX.md#install-the-pdf-commands), then run:

```sh
python -m pip install -e '.[dev]'
ruff check src scripts tests evals
ruff format --check src scripts tests evals
python -m unittest discover -s tests -v
python scripts/check_public_files.py
```

For layout changes, regenerate the fictional example and check the extracted text and every rendered page. Keep issue reports reproducible with fictional data. Send sensitive reports privately. See [SECURITY.md](SECURITY.md).

Use the [fictional conversation suite](evals/README.md) to check skill changes against Codex.
