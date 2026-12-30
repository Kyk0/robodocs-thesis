"""Example code, MuJoCo and ros2_control sources: one chunk per unit, code kept whole."""

import textwrap

import pytest

from robodocs.indexing.parsers import examples, mujoco, ros2_control

PY = textwrap.dedent('''
    # Copyright 2024 Someone
    # Licensed under the Apache License, Version 2.0
    """Shows a minimal publisher.

    More text."""
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--n", type=int)
    args = parser.parse_args()


    # explains the helper
    def helper(x):
        return x + 1


    @decorator
    class Talker(Node):
        def a(self):
            return 1

        def b(self):
            return 2
''').lstrip("\n")

CPP = textwrap.dedent("""
    // Copyright 2016 Open Source Robotics Foundation, Inc.
    #include "rclcpp/rclcpp.hpp"

    namespace demo
    {
    /* A talker node. */
    class Talker : public rclcpp::Node
    {
    public:
      Talker()
      : Node("talker")
      {
        RCLCPP_INFO(get_logger(), "brace in a string: {");
      }

      void tick();
    };

    void Talker::tick()
    {
      if (count_) {
        ++count_;
      }
    }
    }  // namespace demo

    int main(int argc, char * argv[])
    {
      rclcpp::init(argc, argv);
      return 0;
    }
""").lstrip("\n")


def write(tmp_path, name, text):
    path = tmp_path / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def test_python_example_gives_one_chunk_per_function_class_and_file_level_code(tmp_path):
    write(tmp_path, "pkg/talker.py", PY)
    found = examples.example_chunks(tmp_path, ["*"], [], 1800)
    assert [c["name"] for c in found] == ["helper", "Talker", "(file-level code)"]
    helper, talker, rest = found
    assert "# explains the helper" in helper["text"]
    assert "@decorator" in talker["text"]
    assert "File purpose: Shows a minimal publisher." in talker["text"]
    assert "parser.add_argument" in rest["text"]
    assert "Copyright" not in rest["text"]


def test_example_chunk_line_range_points_at_the_code_it_holds(tmp_path):
    write(tmp_path, "pkg/talker.py", PY)
    helper = examples.example_chunks(tmp_path, ["*"], [], 1800)[0]
    first, last = helper["lines"]
    lines = PY.split("\n")
    assert lines[first - 1] == "# explains the helper"
    assert lines[last - 1].strip() == "return x + 1"


def test_a_long_class_is_split_only_between_members_and_repeats_its_header(tmp_path):
    methods = "\n".join(
        f"    def m{i}(self):\n" + "".join(f"        x{j} = {j}\n" for j in range(8))
        for i in range(6)
    )
    write(tmp_path, "big.py", f"class Big(Base):\n{methods}")
    found = examples.example_chunks(tmp_path, ["*"], [], 400)
    assert len(found) > 1
    for chunk in found:
        code = chunk["text"].split("```python\n", 1)[1]
        assert code.count("def m") == code.count("x7 = 7")
    assert "class Big(Base):  # ... (continued)" in found[1]["text"]


def test_cpp_example_ignores_braces_in_strings_and_splits_out_of_class_methods(tmp_path):
    write(tmp_path, "src/talker.cpp", CPP)
    found = examples.example_chunks(tmp_path, ["*"], [], 1800)
    assert [c["name"] for c in found] == ["Talker", "Talker::tick", "main"]


def test_example_include_and_exclude_patterns_and_file_types(tmp_path):
    write(tmp_path, "pkg/a.py", "def f():\n    return 1\n")
    write(tmp_path, "pkg/test/test_a.py", "def test_f():\n    pass\n")
    write(tmp_path, "pkg/README.md", "text")
    got = [rel for _, rel in examples.wanted_files(tmp_path, ["*"], ["*/test/*"])]
    assert got == ["pkg/a.py"]


def test_mujoco_roles_become_their_display_text_and_code_is_untouched():
    text = (
        "See :ref:`display text <target>` and :at:`solref`.\n\n"
        ".. raw:: html\n\n   <script>alert(1)</script>\n\n"
        '.. code-block:: python\n\n   print(":ref:`keep_me`")\n\nAfter the code.\n'
    )
    result = mujoco.prepare_mujoco(text)
    assert "display text and solref" in result
    assert "<script>" not in result
    assert 'print(":ref:`keep_me`")' in result
    assert "After the code." in result


def test_mujoco_chunks_keep_a_long_code_block_whole_and_link_the_section(tmp_path):
    code = "\n".join(f"   mj_step(model, data); // {i}" for i in range(80))
    (tmp_path / "overview.rst").write_text(
        "Overview\n========\n\nIntroduction\n------------\n\n"
        "See :ref:`mj_step`.\n\n.. code-block:: C\n\n" + code + "\n"
    )
    source = {
        "dir": tmp_path,
        "only": ["overview"],
        "label": "MuJoCo 3.3.7",
        "url": "https://docs.example/{path}.html",
        "repo": "https://github.com/example/mujoco",
    }
    found = mujoco.mujoco_chunks("mujoco", source, "abc123", 100, 200, 10)
    assert sum(code in c["text"] for c in found) == 1
    assert all(c["url"].endswith("/overview.html#introduction") for c in found)
    assert all("/blob/abc123/doc/overview.rst" in c["source_url"] for c in found)


PARAMS = textwrap.dedent("""
    cm:
      group:
        enabled:
          type: bool
          default_value: false
          description: Turn the controller on.
          read_only: true
""")


def test_ros2_control_parameter_files_become_readable_text(tmp_path):
    (tmp_path / "params.yaml").write_text(PARAMS)
    page = (
        ":github_url: metadata\nParameters\n==========\n\n"
        ".. generate_parameter_library_details::\n   params.yaml\n\nSee {DISTRO}/{REPOS_FILE_BRANCH}\n"
    )
    text = ros2_control.prepare_control(page, tmp_path, tmp_path, "jazzy", "abc123")
    assert "Parameter ``group.enabled`` (bool)." in text
    assert "Turn the controller on." in text
    assert "default_value: false." in text
    assert ":github_url:" not in text
    assert "jazzy/abc123" in text


@pytest.mark.parametrize("target", ["../outside.yaml", "missing.yaml"])
def test_ros2_control_parameter_file_outside_the_clone_or_missing_is_refused(tmp_path, target):
    root = tmp_path / "repo"
    root.mkdir()
    (tmp_path / "outside.yaml").write_text("cm: {}")
    page = ".. generate_parameter_library_details::\n   " + target
    with pytest.raises(ValueError, match="missing or outside"):
        ros2_control.prepare_control(page, root, root, "jazzy", "abc")
