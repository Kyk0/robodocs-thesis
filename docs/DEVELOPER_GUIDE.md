# Developer guide

How to install RoboDocs on one Linux server with one NVIDIA GPU, how to run it and how to change it. All commands are run from the main folder of the repository.

## What is needed

| Item | Requirement |
|---|---|
| GPU | One NVIDIA GPU. The four models need about 23 GiB, and more memory allows more answers in parallel. The start script is set up for an H100 with 93 GiB. |
| Disk | About 36 GB for the programs, the models, the documentation and the index |
| Software | git, make, curl, Python 3.12 with [uv](https://docs.astral.sh/uv/), vLLM 0.33, a Qdrant server and gitleaks. Node.js 22 only for changes of the web interface. |
| Network | Internet access during the installation, for the models and the documentation |

- **vLLM** needs a Python environment of its own: `uv pip install vllm==0.33.0 --torch-backend=auto` ([documentation](https://docs.vllm.ai)).
- **Qdrant** and **gitleaks** are single programs: [Qdrant releases](https://github.com/qdrant/qdrant/releases), [gitleaks releases](https://github.com/gitleaks/gitleaks/releases). `gitleaks` has to be in the `PATH`.

## Install

```bash
git clone https://github.com/Kyk0/robodocs-thesis robodocs && cd robodocs
make install
cp .env.example .env && chmod 600 .env
```

Fill in the first part of `.env` (see the table below), then start the models, build the index, make the first account and start the app:

```bash
alias rd='PYTHONPATH=backend backend/.venv/bin/python -m'

deploy/robodocs start qdrant
deploy/robodocs start models
rd robodocs.indexing.build.pipeline run
rd robodocs.indexing.build.pipeline verify VERSION --activate

rd robodocs.storage.sql upgrade
rd robodocs.storage.sql create-admin NAME
make check
deploy/robodocs start app
```

`pipeline run` prints the `VERSION` that the next command needs, and `NAME` is the user name of the first administrator.

The settings of a new server in `.env`:

| Setting | Value |
|---|---|
| `VLLM`, `QDRANT_BIN` | full paths of the programs vLLM and Qdrant |
| `HF_HOME`, `QDRANT_STORAGE`, `RAG_DATA` | folders of the models, the vector database and the documentation |
| `APP_DB_PATH` | file of the accounts database |
| `RAG_QDRANT_URL`, `ROBODOCS_MODELS_..._BASE_URL` | already filled in for the ports of the start script |
| `RAG_SAFETY_ENABLED`, `RAG_SAFETY_BLOCK_CONTROVERSIAL` | `true`: the guard model checks every question |
| `RAG_AUTH_MODE` | `accounts`, or `code` for one shared access code |
| `APP_SECRET_KEY` | 32 random bytes; the command that makes the key is in `.env.example` |

`.env` holds passwords and keys, so it must not be added to git.

The first start of the models takes several minutes, because vLLM downloads them. `start models` returns before the answer model is ready; `deploy/robodocs status` shows when it is.

The service listens on 127.0.0.1, port 8090 (`RAG_PORT`). From another computer: `ssh -N -L 8090:127.0.0.1:8090 user@server`, then http://localhost:8090. For more users put a reverse proxy with HTTPS in front of it and set `RAG_ACCESS_CODE`.

## Operate

| Command | What it does |
|---|---|
| `deploy/robodocs start [part]` | starts a part; `stop` and `restart` work the same way |
| `deploy/robodocs status` | shows what runs and the state of the app |
| `deploy/robodocs check` | sends one request to each model |
| `deploy/robodocs logs [part]` | follows a log |

Without a part the command is for the app. Parts: `qdrant`, `embed`, `rerank`, `guard`, `llm`, `app`, `models` (the four models), `all`. If a model does not start because the GPU memory is full, stop all models and start them again: the small ones must start before the answer model. The ports of the models are fixed (8000 to 8003), so one server runs one set of models.

- **Only a checked commit starts.** The app starts only on a clean git tree for whose commit `make check` has passed. For an emergency: `ROBODOCS_SKIP_CHECK_GATE=1 deploy/robodocs restart`.
- **New documentation.** Add an entry to `backend/robodocs/indexing/sources/catalogue.yaml` and run the two builder commands again. RoboDocs keeps running. `rd robodocs.storage.vector.versions activate VERSION` goes back to an older index.
- **Without Hugging Face.** When the models are downloaded, `HF_HUB_OFFLINE=1` in `.env` keeps the model servers from contacting Hugging Face.
- **Lost password.** `rd robodocs.storage.sql reset-password NAME [--reset-2fa]` prints a one-time password.
- **Results page.** The final runs are part of the repository. Development runs are read from the file in `RAG_REGISTRY`, with the folder `bundles` next to it; without this file the page shows the final runs only.
- **Backup.** Copy the accounts database (`APP_DB_PATH`) and keep `APP_SECRET_KEY`; without the key the second factors must be set up again.

## Models

| Part | Model | Port | Task |
|---|---|---|---|
| `llm` | Qwen3.5-9B | 8000 | writes the answers |
| `embed` | Qwen3-Embedding-0.6B | 8001 | turns text into vectors |
| `rerank` | Qwen3-Reranker-0.6B | 8002 | sorts the passages that were found |
| `guard` | Qwen3Guard-Gen-0.6B | 8003 | labels unsafe questions |

- Every model has a fixed revision in `deploy/robodocs`. Another answer model needs `LLM_MODEL` and `LLM_REVISION`.
- The embedding model belongs to the index: another one needs a new index.
- The reranker is started without `--chat-template`, because the back end sends the text already in the format of the model. With the flag the scores would be wrong without an error.
- `--max-model-len 2048` of the reranker fits a question and a passage of 4,000 characters. Longer passages are cut before they are sent.

## Change the code

```bash
make check
make frontend
cd frontend && PYTHON=../backend/.venv/bin/python npm run test:e2e
```

`make check` checks the style and the types of the back end, runs its tests and searches for secrets. `make frontend` checks and builds the web interface. The last command runs the browser tests. None of them needs a GPU. The browser tests need Chromium once: `npx playwright install chromium`. The built web interface in `frontend/dist` is part of the repository, so commit it together with the change in `frontend/src`. The web interface alone, with sample data, starts with `npm ci && npm start` in `frontend/`; see its [README](../frontend/README.md).
