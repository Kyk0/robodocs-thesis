"""Splitting Markdown pages (MkDocs, MyST, Doxygen, Webots) into sections and chunks."""

import textwrap

import pytest

from robodocs.indexing.build.indexer import mkdocs_path
from robodocs.indexing.parsers import markdown

PAGE = textwrap.dedent("""
    ---
    title: ignored front matter
    ---
    # Keepout Filter { #keepout-filter }

    Intro text about the filter, long enough to be kept.

    {{ render_bt_node_ports(page.title) }}

    ## Install on {{ ros2_distro }}

    ```bash
    sudo apt install ros-{{ ros2_distro }}-nav2-bringup

    # a comment line that looks like a heading
    ros2 launch nav2_bringup tb3_simulation_launch.py
    ```

    !!! warning "Attention"
        Do not forget to source the workspace before launching.

    === "Jazzy and newer"
        Use the new parameter name here, which changed in Jazzy.

    ### **`max_vel`**

    Type: `double` Default: `0.5`. The maximum velocity of the robot.
""").lstrip("\n")


def chunks(text=PAGE, max_chars=1800, min_chars=20):
    return markdown.chunk_markdown(text, max_chars, 6000, min_chars, {"ros2_distro": "jazzy"})


def test_sections_get_heading_paths_and_anchors():
    found = chunks()
    assert [c["headings"] for c in found] == [
        ["Keepout Filter"],
        ["Keepout Filter", "Install on jazzy"],
        ["Keepout Filter", "Install on jazzy", "max_vel"],
    ]
    assert [c["anchor"] for c in found] == ["keepout-filter", "install-on-jazzy", "max_vel"]


def test_front_matter_and_macros_are_dropped_and_variables_filled():
    text = "\n".join(c["text"] for c in chunks())
    assert "front matter" not in text
    assert "render_bt_node_ports" not in text
    assert "ros-jazzy-nav2-bringup" in text


@pytest.mark.parametrize("fence", ["```", "~~~"])
def test_fenced_code_with_blank_lines_and_hash_lines_stays_whole(fence):
    code = f'{fence}python\ndef publish():\n    return "node"\n\n# Not a heading\n{fence}'
    found = markdown.chunk_markdown("# Publisher\n\nIntro.\n\n" + code + "\n\nAfter.", 20, 1000, 1)
    assert sum(code in c["text"] for c in found) == 1
    assert all(c["headings"] == ["Publisher"] for c in found)


def test_fenced_code_over_the_hard_limit_is_not_cut():
    code = "```python\n" + "\n".join(f"    call_{i}()" for i in range(60)) + "\n```"
    found = markdown.chunk_markdown(code, 100, 200, 1)
    assert sum(code in c["text"] for c in found) == 1


def test_admonition_and_tab_labels_stay_with_their_body():
    found = chunks(max_chars=50)
    warning = next(c["text"] for c in found if "source the workspace" in c["text"])
    tab = next(c["text"] for c in found if "new parameter name" in c["text"])
    assert warning.startswith("Warning: Attention:")
    assert tab.startswith("Jazzy and newer:")


def test_html_comment_in_a_heading_is_not_part_of_title_or_anchor():
    text = "# Page\n\n## Install <!-- omit in toc -->\n\nRun the installer for the full stack.\n"
    (found,) = markdown.chunk_markdown(text, 1800, 6000, 10)
    assert found["headings"] == ["Page", "Install"]
    assert found["anchor"] == "install"


def test_doxygen_page_line_gives_the_page_title_or_is_dropped():
    titled = "\\page reset Reset simulation\n\nPress the reset button to start over.\n"
    assert markdown.chunk_markdown(titled, 1800, 6000, 10)[0]["headings"] == ["Reset simulation"]
    bare = "\\page plugins\n\n# Overview\n\nThis tutorial adds a plugin to the model.\n"
    (found,) = markdown.chunk_markdown(bare, 1800, 6000, 10)
    assert found["headings"] == ["Overview"]
    assert "\\page" not in found["text"]


def test_webots_markers_are_removed_and_charts_dropped():
    text = textwrap.dedent("""
        # Accelerometer

        %figure "The accelerometer axes."
        ![axes](images/axes.png)
        %end

        %chart
        graph TD
          Solid --> Physics
        %end

        %tab-component "language"
        %tab "C"
        ```c
        void wb_accelerometer_enable(WbDeviceTag tag, int sampling_period);
        ```
        %tab-end
        %end
    """)
    joined = "\n".join(c["text"] for c in markdown.chunk_markdown(text, 1800, 6000, 10))
    assert "%" not in joined
    assert "The accelerometer axes." in joined
    assert "Solid --> Physics" not in joined
    assert "wb_accelerometer_enable" in joined


def test_md_slug_matches_the_mkdocs_table_of_contents():
    assert markdown.md_slug("2. Configure Costmap Filter Info") == "2-configure-costmap-filter-info"
    assert markdown.md_slug("**`use_sim_time`**") == "use_sim_time"


def test_mkdocs_pages_end_in_a_slash_and_index_pages_in_their_folder():
    assert mkdocs_path("getting_started/quickstart") == "getting_started/quickstart/"
    assert mkdocs_path("tutorials/index") == "tutorials/"
    assert mkdocs_path("index") == ""


def test_nav_include_outside_the_repository_is_refused(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "mkdocs.yml").write_text("pages: !include ../outside.yml\n")
    (tmp_path / "outside.yml").write_text("- name: x\n")
    with pytest.raises(ValueError, match="outside the repo"):
        markdown.nav_pages(repo, "mkdocs.yml")
