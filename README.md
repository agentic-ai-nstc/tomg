# Theory of Mind Games (tomg)

Theory of Mind Games is a research framework for Theory of Mind (ToM) in multi-agent games.
It is built for LLM-centric agents and currently focuses on social deduction and negotiation,
with a clean separation between game logic, agent policies, and text I/O. The framework is
designed to grow to additional game types over time.

Primary research focus:
- Negotiation (e.g., CaSiNo, Deal or No Deal)
- Social deduction (e.g., Secret Mafia, Werewolf)
- ToM-driven decision making and strategic communication

## Core Concepts

- Arena: A minimal game engine with typed actions and observations.
- Agents: Callable policies (LLM, random, human) that act on observations.
- Text Interface: A wrapper that renders structured observations into prompts and
  parses text back into actions.
- Registry: Pluggable env/agent registry for clean instantiation by ID.
- Runner: YAML-configured batch runner for reproducible experiments.
- Recording: Per-game replay logs (observations/actions/results) saved by the runner.

## Quickstart

Requirements: Python 3.12+, `uv`.

```bash
uv sync
```

Copy the environment template, then edit `.env` to add your API keys (OpenAI-compatible by default).

```bash
cp .env.example .env
```

CLI quickstart:

```bash
# List registered games and agents
tomg --list

# Run a game using a YAML config (env, agents, and run settings)
tomg --config tomg/configs/mafia/llm.yaml
```

### Example Config (LLM vs LLM)

Full examples live in `tomg/configs/`. Key fields:

- `run.text_mode`: enable text wrapper (prompt render + action parsing)
- `env.id`: game ID (e.g., `SecretMafia-v0`, `CaSiNo-v0`)
- `env.params`: game-specific parameters (players, rounds, ratios)
- `agents[].type`: registry ID (e.g., `llm@v1`, `random@v1`, `human@v1`)
- `agents[].params`: model/provider settings (model name, temperature, tokens)

## Games Included

- SecretMafia-v0 (social deduction)
- CaSiNo-v0 (two-player negotiation)

Each game provides a default text renderer and action parser for LLM agents.

## Project Layout

```
 tomg/
   arena/                # Core engine + games + text wrapper
   agents/               # LLM/random/human agents (registry-backed)
   configs/              # YAML runner configs
   runners/              # Config-driven batch runner
   utils/                # LLM client + helpers
```

## Extending the Framework

### Add a New Game

1. Implement an `Env` in `tomg/arena/games/<YourGame>/env.py`.
2. Provide a text renderer + parser (optional but recommended).
3. Register the environment in `tomg/arena/games/__init__.py` via `register_env`.

### Add a New Agent

1. Implement a callable class that accepts `Observation` and returns `Action`.
2. Register it in `tomg/agents/__init__.py` via `register_agent`.

### Add a New Text Interface

Provide:
- `render(observation) -> str`
- `parse(text, player_id, observation) -> Action`

Then expose via `get_text_interface()` in your Env or pass into `TextEnvWrapper`.

## LLM Providers

The LLM client uses OpenAI-compatible APIs. Supported provider presets:
- openai (default, uses `OPENAI_API_KEY`)
- openrouter (uses `OPENROUTER_API_KEY`)
- vllm (requires `base_url`)
- custom (requires `base_url`)

Override via agent params:

```yaml
params:
  provider: openrouter
  model_name: some/model
  base_url: https://openrouter.ai/api/v1
```
