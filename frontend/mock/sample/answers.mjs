/** Sample data: the one answer that every question gets, its check and the refusal. */
import { chunks } from "./knowledge.mjs";

export const answerMarkdown = `Create the subscription with a QoS profile whose reliability is \`BEST_EFFORT\` [1][2]. For sensor streams the predefined \`qos_profile_sensor_data\` already does this, with a queue depth of 5 [4].

\`\`\`python
from rclpy.qos import QoSProfile, ReliabilityPolicy

qos = QoSProfile(depth=10, reliability=ReliabilityPolicy.BEST_EFFORT)
self.subscription = self.create_subscription(String, 'topic', self.listener_callback, qos)
\`\`\`

The last argument of \`create_subscription\` takes either a queue depth or a \`QoSProfile\` [3]. A best-effort subscription can still connect to a reliable publisher, but not the other way round [1].`;

export const answerHtml = `<p>Create the subscription with a QoS profile whose reliability is <code>BEST_EFFORT</code> <a href="#a1">[1]</a><a href="#a2">[2]</a>. For sensor streams the predefined <code>qos_profile_sensor_data</code> already does this, with a queue depth of 5 <a href="#a4">[4]</a>.</p>
<pre><code class="language-python">from rclpy.qos import QoSProfile, ReliabilityPolicy

qos = QoSProfile(depth=10, reliability=ReliabilityPolicy.BEST_EFFORT)
self.subscription = self.create_subscription(String, 'topic', self.listener_callback, qos)
</code></pre>
<p>The last argument of <code>create_subscription</code> takes either a queue depth or a <code>QoSProfile</code> <a href="#a3">[3]</a>. A best-effort subscription can still connect to a reliable publisher, but not the other way round <a href="#a1">[1]</a>.</p>
`;

export const verify = {
  citations: [1, 2, 4, 3],
  valid_citations: [1, 2, 4, 3],
  invalid_citations: [],
  cited_urls: chunks.slice(0, 4).map((c) => c.url),
  identifiers: [
    "BEST_EFFORT",
    "qos_profile_sensor_data",
    "QoSProfile",
    "ReliabilityPolicy",
    "create_subscription",
  ],
  not_verified: ["ReliabilityPolicy"],
  placeholders: [],
  not_verified_but_in_index: ["ReliabilityPolicy"],
};

export const refusalText =
  "Nothing relevant was found in the indexed documentation for ROS 2 Jazzy.";
