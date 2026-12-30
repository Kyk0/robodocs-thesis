---
name: context/excerpt
version: v1
description: >-
  One retrieved documentation chunk as shown to the model: its number for citations, version,
  title, URL and text. Excerpts are joined with a blank line.
variables:
  n: The excerpt number the model cites, like [1].
  version: The documentation version of the chunk.
  title: The section title of the chunk.
  url: The source URL of the chunk.
  text: The chunk text.
---

[{n}] ({version}) {title}
URL: {url}
{text}
