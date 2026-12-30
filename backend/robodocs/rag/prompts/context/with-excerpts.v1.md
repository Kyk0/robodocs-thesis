---
name: context/with-excerpts
version: v1
description: >-
  User message that puts the numbered excerpts before the request; used by the RAG answer and
  by the error-log mode.
variables:
  excerpts: The excerpts, each rendered with context/excerpt, joined with a blank line.
  request: The user message without excerpts, such as answer/user or debug/user.
---

Documentation excerpts:

{excerpts}

---
{request}
