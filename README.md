# Ollama Cloud Usage

A Hermes Desktop plugin that displays live Ollama Cloud usage:

- Right-side status bar chip with remaining allowance and reset countdown
- Full sidebar page with spend history and per-model token/cost breakdown
- Command palette actions to open or refresh the usage page

## Requirements

- Hermes Agent with Hermes Desktop
- An Ollama Cloud API key in `OLLAMA_API_KEY`
- Python packages needed by the backend routes: `fastapi` and its runtime dependencies

## Install

1. Install this directory as a Hermes plugin.
2. Set `OLLAMA_API_KEY` in your Hermes profile `.env` or `~/.hermes/.env`.
3. Enable the plugin:

```bash
hermes plugins enable ollama-cloud-usage
```

4. Reload desktop plugins, or restart Hermes Desktop.

The backend reads the API key server-side and never exposes it to the renderer.

## Development

```bash
python3 -m unittest discover -s tests -p 'test_cron_regressions.py' -v
uv run --with pytest --with fastapi --with httpx python -m pytest tests -q
node --check desktop/plugin.js
hermes plugins validate .
python3 scripts/health_check.py
```

The health check validates response normalization, live Ollama API shapes, JavaScript syntax, plugin validation, and installed desktop-file synchronization.

## API endpoints

The plugin calls the official Ollama Cloud API with bearer authentication:

- `GET https://ollama.com/api/balance`
- `GET https://ollama.com/api/usage?range=24h|7d|30d&group_by=model`
- `POST https://ollama.com/api/me` (optional; plan metadata only)

Responses are cached briefly to stay below the documented 10 requests/minute rate limit.

## License

MIT
