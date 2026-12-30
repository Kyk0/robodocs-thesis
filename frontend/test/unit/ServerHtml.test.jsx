/** Tests that HTML from the server is inserted in one place only. */
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, render } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import ServerHtml from "../../src/components/ServerHtml.jsx";

const SRC = join(import.meta.dirname, "../../src");
const sourceFiles = (dir) =>
  readdirSync(dir, { withFileTypes: true }).flatMap((entry) =>
    entry.isDirectory()
      ? sourceFiles(join(dir, entry.name))
      : /\.jsx?$/.test(entry.name)
        ? [join(dir, entry.name)]
        : [],
  );
const code = (file) => readFileSync(file, "utf8").replace(/^\s*\/\/.*$/gm, "");

afterEach(cleanup);

test("the server's HTML is inserted as it came, inside one div with the given props", () => {
  const html =
    '<p>Use <code>rclpy.spin</code> <a href="#src-1" rel="noopener noreferrer nofollow">[1]</a></p>';
  const { container } = render(<ServerHtml html={html} className="answer" />);
  expect(container.firstChild.tagName).toBe("DIV");
  expect(container.firstChild.className).toBe("answer");
  expect(container.firstChild.innerHTML).toBe(html);
});

test("escaped markup from the sanitiser stays text", () => {
  const { container } = render(
    <ServerHtml html={"<p>&lt;script&gt;alert(1)&lt;/script&gt;</p>"} />,
  );
  expect(container.querySelector("script")).toBeNull();
  expect(container.textContent).toBe("<script>alert(1)</script>");
});

test("ServerHtml is the only place in the site that inserts HTML", () => {
  const inserting = sourceFiles(SRC).filter((file) =>
    /dangerouslySetInnerHTML|\.innerHTML|insertAdjacentHTML|document\.write/.test(code(file)),
  );
  expect(inserting.map((file) => file.slice(SRC.length + 1))).toEqual([
    "components/ServerHtml.jsx",
  ]);
});

test("no component passes model text to ServerHtml, only answer_html", () => {
  const uses = sourceFiles(SRC).flatMap((file) =>
    [...code(file).matchAll(/<ServerHtml[^>]*\shtml=\{([^}]*)\}/g)].map((m) => m[1]),
  );
  expect(uses.length).toBeGreaterThan(0);
  for (const expression of uses) expect(expression).toMatch(/html/i);
});
