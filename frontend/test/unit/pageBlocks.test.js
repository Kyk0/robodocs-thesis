/** Tests of the reader that splits a documentation page into blocks. */
import { expect, test } from "vitest";
import { inlineParts } from "../../src/lib/inlineText.js";
import { pageBlocks } from "../../src/lib/pageBlocks.js";

test("a page is split into headings, text and code, and the cited passage is marked", () => {
  const passage = "Use a profile.\n\n```python\nqos = 1\n\nx = 2\n```";
  const blocks = pageBlocks(`# Title\nBefore.\n\n${passage}\n\nAfter.`, passage);
  expect(blocks).toEqual([
    { kind: "heading", text: "Title", used: false, level: 1 },
    { kind: "text", text: "Before.", used: false },
    { kind: "text", text: "Use a profile.", used: true },
    { kind: "code", text: "qos = 1\n\nx = 2", used: true },
    { kind: "text", text: "After.", used: false },
  ]);
});

test("reStructuredText: code blocks end where the indent ends, options are not shown", () => {
  const page =
    "Call it:\n\n.. code-block:: yaml\n   :linenos:\n\n    /talker:\n      history: keep_all\n\nAnd then:\n\n.. note:: Only for bags.\n";
  expect(pageBlocks(page).map((b) => [b.kind, b.text])).toEqual([
    ["text", "Call it:"],
    ["code", "/talker:\n  history: keep_all"],
    ["text", "And then:"],
    ["text", "**Note.** Only for bags."],
  ]);
});

test("links and roles keep their words, code stays code", () => {
  const words = (t) =>
    inlineParts(t)
      .map((p) => (p.kind === "code" ? `<${p.text}>` : p.text))
      .join("");
  expect(words("See :doc:`here <../QoS>` and `the page <https://x.org>`_ for ``depth``.")).toBe(
    "See here and the page for <depth>.",
  );
  expect(words(':class:`~rclpy.node.Node` or [the guide](https://x.org) <a id="u"></a>')).toBe(
    "<Node> or the guide ",
  );
});

const cells = (block) =>
  block && {
    head: block.head.map((r) => r.map((c) => c.text)),
    rows: block.rows.map((r) => r.map((c) => c.text)),
  };
const tables = (page) => pageBlocks(page).filter((b) => b.kind === "table");

test("Markdown table: cells, a bar in code, a part after an empty line, the cited passage", () => {
  const page =
    "Before.\n\n| Name | Use |\n|:---|---|\n| `a \\| b` | **one** |\n| short |\n\n| c | next part |\n\nAfter.";
  const blocks = pageBlocks(page, "| c | next part |");
  expect(blocks.map((b) => [b.kind, b.used])).toEqual([
    ["text", false],
    ["table", true],
    ["text", false],
  ]);
  expect(cells(blocks[1])).toEqual({
    head: [["Name", "Use"]],
    rows: [
      ["`a | b`", "**one**"],
      ["short", ""],
      ["c", "next part"],
    ],
  });
});

test("a line with bars that is not a table stays text or code", () => {
  expect(pageBlocks("ros2 topic list | grep scan\nand more").map((b) => b.kind)).toEqual(["text"]);
  expect(pageBlocks("```\n| a | b |\n|---|---|\n```").map((b) => b.kind)).toEqual(["code"]);
});

test("grid table: wrapped lines, a cell over two rows and one over two columns", () => {
  const page = [
    "+------+-------+-----+",
    "| Type | Name  | No. |",
    "+======+=======+=====+",
    "| Reader | first | 1 |",
    "|      | line  |     |",
    "+      +-------+-----+",
    "|      | both        |",
    "+------+-------+-----+",
  ].join("\n");
  const [table] = tables(page);
  expect(cells(table)).toEqual({
    head: [["Type", "Name", "No."]],
    rows: [["Reader", "first line", "1"], ["both"]],
  });
  expect([table.rows[0][0].rows, table.rows[1][0].cols]).toEqual([2, 2]);
});

test("simple table, list-table and csv-table", () => {
  expect(
    cells(
      tables(
        "  ====  =====\n  Key   Value\n  ====  =====\n  a     one\n        two\n  ====  =====",
      )[0],
    ),
  ).toEqual({
    head: [["Key", "Value"]],
    rows: [["a", "one two"]],
  });
  const list =
    ".. list-table::\n   :header-rows: 1\n\n   * - QoS\n     - Value\n   * - Liveliness\n     - :c:macro:`AUTOMATIC`\n\n       More words.\n\nAfter.";
  expect(pageBlocks(list).map((b) => b.kind)).toEqual(["table", "text"]);
  expect(cells(tables(list)[0])).toEqual({
    head: [["QoS", "Value"]],
    rows: [["Liveliness", ":c:macro:`AUTOMATIC`\nMore words."]],
  });
  expect(cells(tables('.. csv-table::\n   :header: "Net", "Prefix"\n\n   "a, b", 24')[0])).toEqual({
    head: [["Net", "Prefix"]],
    rows: [["a, b", "24"]],
  });
});

test("HTML table: only the text is taken", () => {
  const page =
    '<table>\n  <tr><th>Key</th><th>Use</th></tr>\n\n  <tr><td colspan="2"><img src=x onerror=alert(1)>Esc</td></tr>\n</table>';
  const [table] = tables(page);
  expect(cells(table)).toEqual({ head: [["Key", "Use"]], rows: [["Esc"]] });
  expect(table.rows[0][0].cols).toBe(2);
});

test("lists, notes, parameters and wrapped lines", () => {
  const long = "This line of the source is long enough to go on in the";
  expect(pageBlocks(`${long}\nnext one.`)[0].text).toBe(`${long} next one.`);
  expect(pageBlocks("- one\n  goes on\n  - inner\n1. first")[0].items).toEqual([
    { mark: "", depth: 0, text: "one goes on" },
    { mark: "", depth: 1, text: "inner" },
    { mark: "1.", depth: 0, text: "first" },
  ]);
  expect(pageBlocks("::: warning\nTake off the propellers.\n:::")[0].text).toBe(
    "**Warning.** Take off the propellers.",
  );
  expect(pageBlocks(":param args: The arguments.")[0].items[0].text).toBe(
    "``args`` The arguments.",
  );
});

test("section titles stand where their section begins, and a table ends there", () => {
  const page = "| A | B |\n|---|---|\n| 1 | 2 |\n\n| 3 | 4 |\n\nLast words.";
  const headings = [{ start: page.indexOf("| 3"), text: "Limits" }];
  const blocks = pageBlocks(page, "Last words.", headings);
  expect(blocks.map((b) => [b.kind, b.used])).toEqual([
    ["table", false],
    ["heading", false],
    ["text", false],
    ["text", true],
  ]);
});

test("links around code, emphasis and addresses of links show only words", () => {
  const words = (text) => inlineParts(text).map((p) => [p.kind, p.text]);
  expect(words("[`yolox`](https://x.org/a_b)")).toEqual([["link", "yolox"]]);
  expect(words("[`yolox`](../yolox.md)")).toEqual([["code", "yolox"]]);
  expect(words("a _big_ and *small* step, not my_node_name or *args")).toEqual([
    ["text", "a "],
    ["italic", "big"],
    ["text", " and "],
    ["italic", "small"],
    ["text", " step, not my_node_name or *args"],
  ]);
  expect(pageBlocks("Text.\n\n[return]: ../return.md")).toHaveLength(1);
});

test("the size and style of a picture or link are not shown, formulas stay", () => {
  const words = (text) =>
    inlineParts(text)
      .map((p) => p.text)
      .join("");
  expect(pageBlocks('Look:\n\n![](assets/a.png){ width="710px" height="330px" }')).toHaveLength(1);
  expect(words('[Wait](w.md){ .md-button style="margin: 5px" } and [`x`](u){.external}')).toBe(
    "Wait and x",
  );
  expect(words("sum_{i=2} of {j=0}")).toBe("sum_{i=2} of {j=0}");
});

test("only web addresses become links, icons and pictures are left out", () => {
  expect(
    inlineParts("**[Site](https://x.org/a_b_c)**, https://y.org/z. [bad](javascript:alert(1)"),
  ).toEqual([
    { kind: "link", text: "Site", href: "https://x.org/a_b_c", strong: true },
    { kind: "text", text: ", " },
    { kind: "link", text: "https://y.org/z", href: "https://y.org/z" },
    { kind: "text", text: ". " },
    { kind: "text", text: "bad" },
  ]);
  expect(
    inlineParts(":fa-cl-s fa-bus: [![logo](a.png)](https://x.org) 1&nbsp;m")
      .map((p) => p.text)
      .join("")
      .trim(),
  ).toBe("1 m");
});

test("a note keeps its title and its text together", () => {
  expect(pageBlocks('!!! note "Title"\n\n    The words.\n\nAfter.')).toEqual([
    { kind: "text", text: "**Note.** Title\nThe words.", used: false, note: true },
    { kind: "text", text: "After.", used: false },
  ]);
});
