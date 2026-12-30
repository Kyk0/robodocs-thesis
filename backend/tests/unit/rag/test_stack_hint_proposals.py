"""Proposing a stack when a question names a tool or release that is not selected."""

import pytest

from robodocs.rag.retrieval import stack_hint

LABELS = {
    "ROS 2 Jazzy": ["Nav2", "rclpy", "Gazebo Harmonic"],
    "ROS 2 Humble": ["MoveIt 2", "rclpy", "Gazebo Fortress"],
    "Isaac Lab 2.3.2": ["Isaac Lab"],
    "MuJoCo 3.3.7": ["mujoco-3.3.7"],
    "Unitree RL GYM": ["Unitree RL GYM"],
    "Unitree SDK": ["Unitree SDK"],
}


@pytest.mark.parametrize(
    ("question", "current", "expected"),
    [
        ("How do I tune the navigation2 controller?", "ROS 2 Humble", "ROS 2 Jazzy"),
        ("Is this different on Humble?", "ROS 2 Jazzy", "ROS 2 Humble"),
        ("How do I load a model in MuJoCo?", "ROS 2 Jazzy + Isaac Lab 2.3.2", "MuJoCo 3.3.7"),
        ("Train a policy with isaaclab", "", "Isaac Lab 2.3.2"),
        ("Which unitree package reads the IMU?", "ROS 2 Jazzy", "Unitree RL GYM + Unitree SDK"),
    ],
)
def test_a_named_tool_outside_the_stack_is_proposed(question, current, expected):
    assert stack_hint.propose(question, current, LABELS) == expected


@pytest.mark.parametrize(
    ("question", "current"),
    [
        ("How do I create a publisher?", "ROS 2 Jazzy"),
        ("rclpy timers in ROS 2", "ROS 2 Humble"),
        ("Nav2 costmaps", "ROS 2 Jazzy + MuJoCo 3.3.7"),
        ("my moveit2_config package", "MuJoCo 3.3.7"),
    ],
)
def test_nothing_new_named_gives_no_proposal(question, current):
    assert stack_hint.propose(question, current, LABELS) is None


def test_a_tool_name_inside_a_longer_word_is_not_a_mention():
    assert stack_hint.named("my_humble_node and humbleness", LABELS) == set()


def test_choices_follow_the_sources_that_are_loaded():
    labels = stack_hint.choices({"ros2", "nav2-jazzy", "isaaclab"})
    assert labels["ROS 2 Jazzy"] == ["Nav2"]
    assert "Isaac Lab 2.3.2" in labels
    assert not any(label.startswith("MuJoCo") for label in labels)
