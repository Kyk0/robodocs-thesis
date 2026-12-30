/** Some past chats for the user demo, so that the list on the left is not empty. */
import { saveExchange } from "./accounts.mjs";
import { answerHtml, answerMarkdown, verify } from "./sample/answers.mjs";
import { hits } from "./sample/hits.mjs";

export function addPastChats(user) {
  const past = [
    [0.05, "How do I set a best-effort QoS profile on an rclpy subscriber?"],
    [0.1, "What is the default inflation_radius in Nav2?"],
    [1, "Send RSL-RL metrics to Weights & Biases"],
    [1.1, "How do I create a manager-based RL environment in Isaac Lab?"],
    [3, "colcon build: package not found after sourcing"],
    [4, "Which Gazebo version goes with ROS 2 Jazzy?"],
    [5, "Load a URDF into MuJoCo"],
    [16, "Use ros2_control with a mock hardware component"],
    [20, "Difference between MoveIt 2 planning pipelines"],
  ];
  for (const [days, question] of past.toReversed()) {
    const asked = { stack: "ROS 2 Jazzy", rag: { rag: true }, generation: {} };
    const id = saveExchange(user, null, question, [
      { role: "user", content: question, sources: null },
      {
        role: "assistant",
        content: answerMarkdown,
        sources: hits.map(({ n, title, url, version }) => ({ n, title, url, version })),
        answer_html: answerHtml,
        meta: {
          rag: true,
          debug: false,
          status: "done",
          asked,
          result: {
            answer_id: `past-${days}`,
            finish_reason: "stop",
            stack: asked.stack,
            followup: null,
            verify,
          },
        },
      },
    ]);
    const chat = user.chats.find((one) => one.id === id);
    chat.created = chat.updated = Date.now() / 1000 - days * 86_400;
  }
}
