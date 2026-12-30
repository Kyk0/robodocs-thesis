/** All supported tools as tiles that lead to the sources page. */
import { Link } from "react-router";
import { TileContent, tileClass } from "../../components/ToolTile.jsx";
import { KNOWLEDGE } from "../../lib/evaluation.js";
import { TOOLS } from "../../lib/tools.js";
import Block from "./Block.jsx";

export default function Tools() {
  return (
    <Block
      id="tools"
      title={`${KNOWLEDGE.tools} robotics tools, one place to ask`}
      text="Every tool is stored with its version, so an answer for ROS 2 Humble never mixes with Jazzy. Open one to see what is inside."
    >
      <ul className="grid grid-cols-3 gap-2.5 sm:grid-cols-6 lg:grid-cols-9">
        {TOOLS.map((tool) => (
          <li key={tool.name}>
            <Link to={`/sources?tool=${encodeURIComponent(tool.name)}`} className={tileClass}>
              <TileContent tool={tool} />
            </Link>
          </li>
        ))}
      </ul>
      <p className="mt-5 text-sm text-muted">Logos belong to their projects.</p>
    </Block>
  );
}
