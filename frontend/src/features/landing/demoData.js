/** Three stored answers of the evaluation, shortened, for the first screen. */

export const DEMOS = [
  {
    tool: "Nav2",
    question: "What is the default value of inflation_radius in the Nav2 inflation layer?",
    answer: "The default value is `0.55` [1].",
    source: "Inflation Layer Parameters",
    url: "https://docs.nav2.org/jazzy/configuration_and_development/configuration_guide/core_servers/costmap_2d/costmap_plugins/inflation/#inflation-layerinflation_radius",
  },
  {
    tool: "RSL-RL",
    question: "How do I send my RSL-RL training metrics to Weights & Biases?",
    answer:
      'Under the `logger` key use a dictionary with `class_name` set to `"WandbLogWriter"` and a `project_name` [1].',
    source: "Runner Configuration, Logger",
    url: "https://leggedrobotics.github.io/rsl_rl/guide/configuration.html#logger",
  },
  {
    tool: "rclpy",
    question: "What arguments does ClockHandle.set_ros_time_add take?",
    answer:
      "The documentation does not contain this method. There is `set_ros_time_override`, which takes a `time_point` [1].",
    source: "rclpy.clock.ClockHandle",
    url: "https://github.com/ros2/rclpy/blob/8028a6c349422046bac87c650652b02817e3cd28/rclpy/rclpy/clock.py#L149-L175",
  },
];
