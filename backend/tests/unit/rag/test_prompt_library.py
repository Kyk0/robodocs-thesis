"""Prompt files: the app's library loads, versions are found, and malformed files are refused."""

import pytest

from robodocs.rag import prompts
from robodocs.rag.prompts import PromptError, PromptLibrary

GOOD = """---
name: {name}
version: {version}
description: A test prompt.
variables:
  question: The question.
---

Answer {{question}} briefly.
"""


def write(folder, name="greet", version="v1", text=None):
    path = folder / f"{name}.{version}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text or GOOD.format(name=name, version=version))
    return path


def test_the_apps_own_prompts_all_load_and_declare_their_variables():
    everything = prompts.library.all()
    assert {p.name for p in everything} >= {"answer/system-rag", "context/excerpt"}
    for prompt in everything:
        assert prompt.description
        assert prompt.template.strip()


def test_the_answer_prompt_has_several_versions_oldest_first():
    versions = prompts.library.versions("answer/system-rag")
    assert versions == sorted(versions, key=lambda v: int(v[1:]))
    assert {"v2", "v3"} <= set(versions)


def test_rendering_fills_every_declared_variable(tmp_path):
    write(tmp_path)
    prompt = PromptLibrary(tmp_path).get("greet")
    assert prompt.render(question="why?") == "Answer why? briefly."


def test_rendering_with_a_missing_or_unknown_variable_is_an_error(tmp_path):
    write(tmp_path)
    prompt = PromptLibrary(tmp_path).get("greet")
    with pytest.raises(PromptError, match="missing variables"):
        prompt.render()
    with pytest.raises(PromptError, match="unknown variables"):
        prompt.render(question="q", other="x")


def test_a_prompt_with_several_versions_must_be_asked_for_by_version(tmp_path):
    write(tmp_path, version="v1")
    write(tmp_path, version="v2")
    library = PromptLibrary(tmp_path)
    with pytest.raises(PromptError, match="name one"):
        library.get("greet")
    assert library.get("greet", "v2").version == "v2"
    with pytest.raises(PromptError, match="no version 'v9'"):
        library.get("greet", "v9")


def test_an_unknown_prompt_name_is_an_error(tmp_path):
    write(tmp_path)
    with pytest.raises(PromptError, match="unknown prompt"):
        PromptLibrary(tmp_path).get("missing")
    with pytest.raises(PromptError, match="bad prompt name"):
        PromptLibrary(tmp_path).get("../etc/passwd")


def test_prompts_in_folders_are_named_by_their_path(tmp_path):
    write(tmp_path / "answer", "inner")
    path = tmp_path / "answer" / "inner.v1.md"
    path.write_text(GOOD.format(name="answer/inner", version="v1"))
    assert PromptLibrary(tmp_path).names() == ["answer/inner"]


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("no front matter\n", "expected '---'"),
        (GOOD.format(name="other", version="v1"), "the path says"),
        (GOOD.format(name="greet", version="v2"), "the path says"),
        (GOOD.replace("{{question}}", "{{other}}").format(name="greet", version="v1"), "differ"),
        (
            GOOD.replace("description: A test prompt.\n", "").format(name="greet", version="v1"),
            "exactly",
        ),
        (GOOD.replace("{{question}}", "{{question").format(name="greet", version="v1"), "greet"),
    ],
)
def test_a_malformed_prompt_file_is_refused_with_its_path(tmp_path, text, message):
    path = write(tmp_path, text=text)
    with pytest.raises(PromptError, match=message) as error:
        PromptLibrary(tmp_path).names()
    assert str(path) in str(error.value)


def test_a_markdown_file_that_is_not_a_prompt_is_refused_except_the_readme(tmp_path):
    write(tmp_path)
    (tmp_path / "README.md").write_text("About these prompts.")
    assert PromptLibrary(tmp_path).names() == ["greet"]
    (tmp_path / "notes.md").write_text("stray notes")
    with pytest.raises(PromptError, match="expected '---'"):
        PromptLibrary(tmp_path).names()


def test_a_missing_prompt_folder_is_an_error(tmp_path):
    with pytest.raises(PromptError, match="prompt folder not found"):
        PromptLibrary(tmp_path / "nowhere").names()
