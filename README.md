# RoboDocs

RoboDocs answers questions about robotics software such as ROS 2, Nav2 and Isaac Lab from the official documentation and shows the source of every fact. It runs on one Linux server with one GPU. No question leaves the server.

![An answer with numbered citations and the cited page beside it](docs/images/answer.png)

*The picture shows the web interface with its sample data.*

## Features

- Answers with numbered citations. A click opens the cited page beside the chat with the passage marked.
- Searches only the documentation of the chosen versions, for example ROS 2 Jazzy with Nav2.
- Says so when the documentation has no answer.
- Follow-up questions, explanations of error logs, and a comparison with an answer from memory.
- Personal accounts with a second factor, saved chats and an administration page.
- A knowledge base that is built from a catalogue of 64 public sources of 36 tools.

## How it works

1. The knowledge base builder downloads the documentation, splits it into passages and stores them in Qdrant.
2. A question is searched by meaning and by keywords. A second model sorts the passages that were found.
3. The answer model gets at most six passages and writes the answer with citations.
4. RoboDocs checks the citations and the code names before it shows the result.

| Part | Built with |
|---|---|
| Back end | Python 3.12, FastAPI, Qdrant, SQLite |
| Models, served by vLLM | Qwen3.5-9B for the answers, Qwen3-Embedding-0.6B, Qwen3-Reranker-0.6B and the guard model Qwen3Guard-Gen-0.6B |
| Web interface | React, Tailwind CSS, Vite |

## Quick start

Only the web interface, with sample data and without a GPU (Node.js 22):

```bash
cd frontend && npm ci && npm start
```

Then open http://localhost:5180 and sign in with `demo` / `demo`.

The whole system needs a GPU, vLLM and Qdrant. The [developer guide](docs/DEVELOPER_GUIDE.md) describes the installation step by step.

## Structure

| Path | Content |
|---|---|
| `backend/robodocs/` | web service (`server/`), answer pipeline (`rag/`), builder of the knowledge base (`indexing/`), model clients (`llm/`), storage, evaluation, settings (`config/`) |
| `backend/tests/` | automated tests of the back end |
| `frontend/` | web interface, its sample server (`mock/`) and tests |
| `deploy/robodocs` | starts and stops the services |
| `docs/` | documentation |

## Documentation

- [User guide](docs/USER_GUIDE.md): how to use RoboDocs
- [Developer guide](docs/DEVELOPER_GUIDE.md): install, run and change RoboDocs
- [Web interface](frontend/README.md): how the front end is built

## Known vulnerabilities

The dependency scan of 22 December 2026 found no known vulnerability in the installed back end and the web interface. It found one critical and three high ones in the separate environment of the model servers. They are accepted for these reasons:

| Package | Finding | Why it is accepted |
|---|---|---|
| orjson 3.13.0 | CVE-2026-120506, critical | No corrected release exists. The bug needs nested arrays of a certain shape. The model servers listen on 127.0.0.1 only, and RoboDocs sends them requests of a fixed form. |
| orjson 3.13.0 | CVE-2026-111186, high | The same. The user controls only the text inside strings, not the lists around it. |
| orjson 3.13.0 | CVE-2026-111182, high | It needs JSON keys chosen by an attacker. RoboDocs sets all keys itself. |
| transformers 5.20.2 | CVE-2026-145808, high | It concerns the command `transformers serve`, which RoboDocs does not use. vLLM 0.33.0 does not allow the corrected version yet. |

The optional extra `gpu` of the back end, which RoboDocs does not need, pins the same version of transformers. The packages have to be updated when corrected releases can be installed.

## About

RoboDocs is the software of a bachelor's thesis at Vilnius University by Kyrylo Kolesnichenko.
