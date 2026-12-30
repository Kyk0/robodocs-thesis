# Web interface

React 19, React Router, Tailwind CSS and Vite, in plain JavaScript. The code is in `src/`, the built site in `dist/`. The build is part of the repository, because the server has no Node.js: the back end serves `dist/` and the API from one address.

## Work on it

Node.js 22.12 or newer.

Run `npm ci` once, then:

| Command | What it does |
|---|---|
| `npm start` | the site with sample data on http://localhost:5180 |
| `npm run lint` | ESLint, no warnings allowed |
| `npm run format` | Prettier |
| `npm run test:unit` | unit tests |
| `npm run build` | writes `dist/` |
| `PYTHON=../backend/.venv/bin/python npm run test:e2e` | browser tests |
| `RAG_BACKEND=http://127.0.0.1:8090 npm run dev` | the site against a running server |

`make frontend` in the main folder runs all checks and the build. Commit `dist/` together with the change in `src/`.

## Sample data

`npm start` runs the small server in `mock/`. **Its answers and numbers are invented and are not results of RoboDocs.** The accounts are `demo` / `demo` and `admin` / `admin`. Every question gets the same answer, and special words in a question show other states:

| Word | State |
|---|---|
| `fail` | the model is not reachable |
| `break` | the answer stops halfway |
| `long` | the answer is cut off |
| `firmware` | the question is declined |

`MOCK_LLM=asleep npm start` shows the page while the model is not running, `MOCK_AUTH=code npm start` the mode without accounts.

## Pages

| Address | Page | For | Folder in `src/features/` |
|---|---|---|---|
| `/`, `/contact` | start page, contact | everyone | `landing` |
| `/results` | results and stored runs | everyone | `results` |
| `/sources` | search in the documentation, list of the tools | everyone | `sources` |
| `/login` | sign in, request an account | everyone | `auth` |
| `/chat`, `/chat/<id>` | chat | users | `chat` |
| `/account` | second factor, password, answer settings | users | `account` |
| `/admin`, `/ops` | accounts, operation | administrators | `admin`, `metrics` |

## Structure

| Folder | Content |
|---|---|
| `src/app/` | addresses, header, frame of the pages |
| `src/api/` | requests to the server; only `client.js` calls `fetch` |
| `src/lib/`, `src/hooks/` | helpers and shared state |
| `src/components/` | parts that several pages use, with `ui/` for controls and `charts/` |
| `mock/` | sample server |
| `test/` | unit tests and browser tests |

`POST /api/ask/stream` returns an answer as one JSON object per line: `sources`, many `token`, then `done` with the final text, the citations and the times, or `error`. `useConversation.js` reads them, `Turn.jsx` shows the answer and `SourcePanel.jsx` opens the cited page.

The numbers of the evaluation are in `src/lib/evaluation.js`. A unit test compares them with the stored scores in `backend/robodocs/server/results/final/`.
