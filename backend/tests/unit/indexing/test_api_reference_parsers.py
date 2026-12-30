"""One chunk per documented Python class or function, and per documented C++ symbol."""

import textwrap

from robodocs.indexing.parsers import cpp_api, python_api

CORE = textwrap.dedent('''
    """Core module."""


    def spin(node, timeout=None):
        """Process callbacks until the node is shut down."""


    def _helper():
        """Private: not listed."""


    class Node(Base):
        """A node that owns publishers.

        More text.
        """

        queue: int = 10
        """Depth of the queue."""

        def __init__(self, name):
            pass

        def create_timer(self, period):
            """Create a timer."""

        def undocumented(self):
            pass

        @property
        def name(self):
            """The node name."""
''').lstrip("\n")


def python_tree(tmp_path):
    docs = tmp_path / "docs"
    (docs / "api").mkdir(parents=True)
    (docs / "api" / "core.rst").write_text("Core\n====\n\n.. automodule:: pkg.core\n")
    code = tmp_path / "src"
    (code / "pkg").mkdir(parents=True)
    (code / "pkg" / "core.py").write_text(CORE)
    (code / "pkg" / "_private.py").write_text("def f():\n    '''Hidden.'''\n")
    (code / "pkg" / "other.py").write_text("def g():\n    '''Not in the docs.'''\n")
    return docs, code


def python_chunks(tmp_path, max_chars=1800):
    docs, code = python_tree(tmp_path)
    return {c["symbol"]: c for c in python_api.api_chunks([code], docs, max_chars, 6000)}


def test_only_public_symbols_of_documented_modules_are_indexed(tmp_path):
    found = python_chunks(tmp_path)
    assert set(found) == {
        "pkg.core.spin",
        "pkg.core.Node",
        "pkg.core.Node.create_timer",
        "pkg.core.Node.name",
    }


def test_function_chunk_holds_signature_and_docstring(tmp_path):
    chunk = python_chunks(tmp_path)["pkg.core.spin"]
    assert chunk["kind"] == "function"
    assert chunk["text"].startswith("function pkg.core.spin\nspin(node, timeout=None)")
    assert "Process callbacks until the node is shut down." in chunk["text"]
    assert chunk["page"] == "api/core"


def test_class_chunk_lists_fields_and_public_methods(tmp_path):
    chunk = python_chunks(tmp_path)["pkg.core.Node"]
    assert chunk["text"].startswith("class pkg.core.Node(Base)\nNode(self, name)")
    assert "- queue: int = 10\n    Depth of the queue." in chunk["text"]
    assert "Methods: create_timer, undocumented, name" in chunk["text"]


def test_methods_are_kinded_and_properties_are_told_apart(tmp_path):
    found = python_chunks(tmp_path)
    assert found["pkg.core.Node.create_timer"]["kind"] == "method"
    assert found["pkg.core.Node.name"]["kind"] == "property"


def test_a_long_docstring_is_split_into_chunks_within_the_limit(tmp_path):
    docs, code = python_tree(tmp_path)
    paragraphs = "\n\n".join(f"Paragraph {i} " + "word " * 40 for i in range(12))
    (code / "pkg" / "core.py").write_text(f'def big():\n    """{paragraphs}"""\n')
    found = python_api.api_chunks([code], docs, 600, 6000)
    assert len(found) > 1
    assert all(len(c["text"]) <= 600 for c in found)
    assert all(c["text"].startswith("function pkg.core.big") for c in found)


CPP_HEADER = textwrap.dedent("""
    #ifndef PKG__NODE_HPP_
    #define PKG__NODE_HPP_

    namespace pkg
    {

    /// Spin the node.
    /**
     * \\param[in] node The node to spin.
     * \\return nothing
     */
    PKG_PUBLIC
    void
    spin(Node::SharedPtr node);

    /// The node class.
    class PKG_PUBLIC Node : public Base
    {
    public:
      /// Get the name.
      const char *
      get_name() const
      {
        return name_;
      }

      void undocumented_method();

      /// Number of retries.
      int retries = 3;

    protected:
      /// Protected: not listed.
      void protected_method();

    private:
      std::string name_;
    };

    namespace detail
    {
    /// Implementation detail.
    void hidden_fn();
    }  // namespace detail

    }  // namespace pkg
    #endif
""")


def cpp_symbols(undocumented=False):
    return {s["name"]: s for s in cpp_api.header_symbols(CPP_HEADER, undocumented)}


def test_cpp_lists_public_documented_symbols_only():
    assert set(cpp_symbols()) == {"pkg::spin", "pkg::Node", "pkg::Node::get_name"}


def test_cpp_undocumented_members_are_added_only_when_asked():
    wanted = cpp_symbols(undocumented=True)
    assert "pkg::Node::undocumented_method" in wanted
    assert wanted["pkg::Node::undocumented_method"]["body"] == ""
    assert "pkg::Node::protected_method" not in wanted
    assert "pkg::detail::hidden_fn" not in wanted


def test_cpp_doxygen_commands_are_turned_into_words():
    body = cpp_symbols()["pkg::spin"]["body"]
    assert "Spin the node." in body
    assert "Parameter[in] node The node to spin." in body
    assert "\\" not in body


def test_cpp_class_chunk_has_members_and_the_line_range_of_its_header():
    symbol = cpp_symbols()["pkg::Node"]
    assert "- int retries = 3\n    Number of retries." in symbol["body"]
    first, last = symbol["lines"]
    lines = CPP_HEADER.split("\n")
    assert lines[first - 1].startswith("class PKG_PUBLIC Node")
    assert lines[last - 1] == "};"


def test_cpp_class_methods_point_to_the_doxygen_page_of_their_class(tmp_path):
    header = tmp_path / "pkg" / "include" / "pkg" / "node.hpp"
    header.parent.mkdir(parents=True)
    header.write_text(CPP_HEADER)
    (tmp_path / "pkg" / "src").mkdir()
    (tmp_path / "pkg" / "src" / "node.cpp").write_text("/// not a header\nvoid impl();\n")
    found = {c["symbol"]: c for c in cpp_api.cpp_api_chunks(["pkg"], tmp_path, 1800, 6000)}
    assert found["pkg::Node::get_name"]["page"] == "pkg/generated/classpkg_1_1Node"
    assert found["pkg::spin"]["page"] is None
    assert "pkg::impl" not in found


def test_doxygen_page_names_double_underscores_and_join_namespaces():
    assert (
        cpp_api.doxygen_page("rclcpp_action", "class", "rclcpp_action::Client")
        == "rclcpp_action/generated/classrclcpp__action_1_1Client"
    )
