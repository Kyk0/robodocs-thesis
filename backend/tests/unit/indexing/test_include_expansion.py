"""Expanding Sphinx includes and tutorial formatter directives into page text."""

import textwrap

from robodocs.indexing.parsers import rst, rst_includes, sphinx

CPP_TUTORIAL = textwrap.dedent("""
    #include <rclcpp/rclcpp.hpp>
    // BEGIN_SUB_TUTORIAL callback
    void cb() { do_it(); }
    // END_SUB_TUTORIAL
    int main() {
      int ignored_before_text = 0;
      // BEGIN_TUTORIAL
      // Setup
      // ^^^^^
      // We create the node first.
      auto node = rclcpp::Node::make_shared("demo");
      // The callback is:
      // CALL_SUB_TUTORIAL callback
      // END_TUTORIAL
      return 0;
    }
""")


def sphinx_tree(tmp_path):
    (tmp_path / "docs" / "pg").mkdir(parents=True)
    (tmp_path / "code").mkdir()
    (tmp_path / "code" / "T.cpp").write_text("a\n//BEGIN\n        x = 1;\n        y = 2;\n//!\nz\n")
    (tmp_path / "docs" / "pg" / "frag.rst").write_text("Fragment for |Foo|.\n")
    (tmp_path / "docs" / "al.include").write_text(
        ".. |Foo| replace:: :cpp:class:`Foo <ns::Foo>`\n.. |Bar| replace:: :ref:`the bar<lbl>`\n"
    )
    return tmp_path


def expand(root, page, subs=None):
    return sphinx.expand(page, root / "docs" / "pg", root / "docs", root, subs or {})


def test_literalinclude_is_sliced_dedented_and_wrapped_in_a_code_block(tmp_path):
    root = sphinx_tree(tmp_path)
    page = (
        ".. literalinclude:: /../code/T.cpp\n   :language: c++\n   :start-after: //BEGIN\n"
        "   :end-before: //!\n   :dedent: 8\n"
    )
    out = expand(root, page)
    assert ".. code-block:: c++" in out
    assert "   x = 1;" in out
    assert "BEGIN" not in out
    assert "z" not in out


def test_literalinclude_lines_option_keeps_only_the_named_lines(tmp_path):
    root = sphinx_tree(tmp_path)
    out = expand(root, ".. literalinclude:: /../code/T.cpp\n   :lines: 1,5\n")
    assert "   a" in out
    assert "   //!" in out
    assert "x = 1" not in out


def test_substitutions_are_replaced_and_unknown_ones_are_left(tmp_path):
    root = sphinx_tree(tmp_path)
    subs = sphinx.read_substitutions([root / "docs" / "al.include"])
    assert subs == {"Foo": "Foo", "Bar": "the bar"}
    out = expand(root, "See |Foo| and |Unknown|.\n\n.. include:: frag.rst\n", subs)
    assert "See Foo and |Unknown|." in out
    assert "Fragment for Foo." in out


def test_include_of_a_path_outside_the_clone_is_dropped(tmp_path):
    root = sphinx_tree(tmp_path / "clone")
    (tmp_path / "secret.txt").write_text("SECRET")
    out = expand(root, ".. literalinclude:: ../../../secret.txt\n")
    assert "SECRET" not in out


def test_tutorial_formatter_keeps_prose_headings_code_and_called_parts():
    result = rst_includes.tutorial_to_rst(CPP_TUTORIAL, "c++")
    assert "ignored_before_text" not in result
    assert "return 0" not in result
    assert "Setup\n^^^^^\nWe create the node first." in result
    assert "void cb() { do_it(); }" in result
    assert result.count(".. code-block::") == 2


def test_expand_includes_drops_raw_html_and_files_outside_the_root(tmp_path):
    (tmp_path / "doc" / "src").mkdir(parents=True)
    (tmp_path / "doc" / "src" / "t.cpp").write_text(CPP_TUTORIAL)
    (tmp_path / "doc" / "x.launch.py").write_text("from launch import LaunchDescription\n")
    (tmp_path / "secret.txt").write_text("outside")
    page = textwrap.dedent("""
        Tutorial
        ========

        Intro text that is long enough to be kept as a chunk.

        .. raw:: html

            <iframe src="https://example.org/video"></iframe>

        .. tutorial-formatter:: ./src/t.cpp

        .. literalinclude:: ./x.launch.py

        .. literalinclude:: ../secret.txt
    """)
    text = rst_includes.expand_includes(page, tmp_path / "doc", tmp_path / "doc")
    assert "iframe" not in text
    assert "outside" not in text
    assert ".. code-block:: python\n\n   from launch import LaunchDescription" in text
    found = rst.chunk_file(text, 1800, 6000, 40)
    assert [c["headings"] for c in found] == [["Tutorial"], ["Tutorial", "Setup"]]
