/** Sample data: the list of sources and a few passages. The list is the one of the final index. */
import { readFileSync } from "node:fs";

const INDEX = JSON.parse(readFileSync(new URL("./index.json", import.meta.url), "utf8"));
const sources = INDEX.sources;
const extra = [...new Set(Object.values(sources).map((s) => s.label))]
  .filter(
    (label) =>
      !["ROS 2 Jazzy", "ROS 2 Humble", "Isaac Lab 2.3.2", "REP 2000 (all ROS 2 distros)"].includes(
        label,
      ),
  )
  .sort();
const chunkTotal = Object.values(sources).reduce((sum, s) => sum + s.chunks, 0);

export const stats = {
  mock: true,
  built: INDEX.built,
  seconds: 1312,
  embed_model: "Qwen/Qwen3-Embedding-0.6B",
  dim: 1024,
  max_chunk_chars: 2000,
  commit: "c8d0ae6",
  chunks: chunkTotal,
  avg_chars: 912,
  max_chars: 7944,
  over_limit: 210,
  llm: "Qwen/Qwen3.5-9B",
  top_k: 6,
  thinking: false,
  doc_types: { guide: 30110, api: 8410, release_notes: 2683 },
  rerank_model: "Qwen/Qwen3-Reranker-0.6B",
  refusal_threshold: 0.9,
  context_budget: 4000,
  version: INDEX.index_version,
  content_id: INDEX.index_version,
  stack_choices: { ros: ["ROS 2 Jazzy", "ROS 2 Humble"], isaac: "Isaac Lab 2.3.2", extra },
  stack_tools: {
    "ROS 2 Jazzy": ["Nav2", "rclcpp", "rclpy", "ros2_control"],
    "ROS 2 Humble": ["MoveIt 2", "rclcpp", "rclpy"],
  },
  extra_stacks: extra,
  updates: [],
  sources,
};

const ROS = "https://docs.ros.org/en/jazzy";
export const chunks = [
  chunk(
    101,
    "ros2",
    "ROS 2 Jazzy",
    "Concepts > Quality of Service settings > QoS profiles",
    `${ROS}/Concepts/Intermediate/About-Quality-of-Service-Settings.html#qos-profiles`,
    "Profiles allow developers to focus on their applications without worrying about every QoS setting. A QoS profile defines a set of policies that are expected to go well together for a particular use case. The currently defined QoS profiles are: Default QoS settings for publishers and subscriptions, Services, Sensor data (best effort reliability, smaller queue depth) ...",
  ),
  chunk(
    102,
    "rclpy-jazzy-api",
    "ROS 2 Jazzy",
    "rclpy.qos > QoSProfile",
    "https://docs.ros.org/en/jazzy/p/rclpy/api/qos.html#rclpy.qos.QoSProfile",
    "class rclpy.qos.QoSProfile(**kwargs)\n    A class encapsulating settings for a QoS profile.\n    reliability: RELIABLE or BEST_EFFORT\n    history: HistoryPolicy; depth: int",
  ),
  chunk(
    103,
    "ros2",
    "ROS 2 Jazzy",
    "Tutorials > Writing a simple publisher and subscriber (Python) > Write the subscriber node",
    `${ROS}/Tutorials/Beginner-Client-Libraries/Writing-A-Simple-Py-Publisher-And-Subscriber.html#write-the-subscriber-node`,
    "self.subscription = self.create_subscription(String, 'topic', self.listener_callback, 10)\nThe subscriber node's code is nearly identical to the publisher's.",
  ),
  chunk(
    104,
    "ros2",
    "ROS 2 Jazzy",
    "How-to Guides > Using QoS overrides",
    `${ROS}/How-To-Guides/Overriding-QoS-Policies-For-Recording-And-Playback.html`,
    "Use qos_profile_sensor_data for sensor streams; it uses best effort reliability and a depth of 5.",
  ),
  chunk(
    105,
    "ros2-humble",
    "ROS 2 Humble",
    "Concepts > Quality of Service settings",
    "https://docs.ros.org/en/humble/Concepts/Intermediate/About-Quality-of-Service-Settings.html",
    "The base QoS profile currently includes settings for the following policies: History, Depth, Reliability, Durability ...",
  ),
];

function chunk(id, source, version, title, url, text) {
  return {
    id,
    page_id: `page-${id}`,
    source,
    version,
    title,
    url,
    text,
    file: url.split("/").pop(),
    doc_type: "guide",
  };
}
