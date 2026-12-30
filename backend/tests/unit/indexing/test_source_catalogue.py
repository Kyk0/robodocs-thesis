"""The catalogue of documentation sources and the stack choices, as data files."""

import textwrap
from pathlib import Path

import pytest
from fixtures.catalogue import entry, write_catalogue

from robodocs.indexing.sources.catalogue import Catalogue, load_catalogue, load_stacks


def test_packaged_catalogue_loads_and_every_source_has_a_licence_and_terms():
    catalogue = load_catalogue()
    assert len(catalogue) > 10
    for source in catalogue.values():
        assert source.licence
        assert source.terms.startswith("https://")


def test_packaged_stacks_name_labels_that_a_source_provides():
    catalogue = load_catalogue()
    stacks = load_stacks(catalogue=catalogue)
    offered = (*stacks.ros, stacks.isaac, *stacks.extra)
    assert set(offered) <= catalogue.labels()


def test_every_packaged_source_is_switched_on_by_some_stack_label():
    catalogue = load_catalogue()
    stacks = load_stacks()
    for key, source in catalogue.items():
        words = source.stack_words
        assert any(w in label.lower() for w in words for label in stacks.labels()), (
            f"{key} is never selected by a stack label"
        )


def test_a_valid_file_loads_with_unset_fields_left_out_of_the_legacy_shape(tmp_path):
    catalogue = load_catalogue(write_catalogue(tmp_path, "alpha"))
    assert isinstance(catalogue, Catalogue)
    source = catalogue["alpha"]
    assert source.folder(Path("/data/raw")) == Path("/data/raw/alpha/docs")
    legacy = source.legacy(Path("/data/raw"))
    assert "nav" not in legacy
    assert legacy["skip"] == []
    assert legacy["own_release_notes"] == []


def test_one_new_entry_with_only_the_required_fields_is_accepted_and_listed(tmp_path):
    catalogue = load_catalogue(write_catalogue(tmp_path, "alpha", "newtool"))
    legacy = catalogue.legacy(Path("/data/raw"))
    assert list(legacy) == ["alpha", "newtool"]
    assert legacy["newtool"]["dir"] == Path("/data/raw/newtool/docs")
    assert legacy["newtool"]["label"] == "Newtool 1.0"
    assert legacy["newtool"]["skip"] == []


@pytest.mark.parametrize("field", ["licence", "stack_words", "terms", "repo"])
def test_a_missing_required_field_names_the_source_and_the_field(tmp_path, field):
    lines = [line for line in entry("alpha").splitlines() if not line.strip().startswith(field)]
    path = tmp_path / "catalogue.yaml"
    path.write_text("\n".join(lines))
    with pytest.raises(ValueError, match=rf"(?s)'alpha'.*{field}"):
        load_catalogue(path)


def test_an_unknown_field_is_refused(tmp_path):
    path = write_catalogue(tmp_path, "alpha")
    path.write_text(path.read_text() + "  colour: blue\n")
    with pytest.raises(ValueError, match="colour"):
        load_catalogue(path)


def test_a_repeated_source_key_is_refused(tmp_path):
    with pytest.raises(ValueError, match="duplicate key 'alpha'"):
        load_catalogue(write_catalogue(tmp_path, "alpha", "alpha"))


def test_sources_sharing_a_clone_must_name_the_same_repo_and_ref(tmp_path):
    other = entry("beta").replace("beta/docs", "alpha/other").replace("ref: main", "ref: dev")
    with pytest.raises(ValueError, match="share the clone"):
        load_catalogue(write_catalogue(tmp_path, "alpha", extra=other))


@pytest.mark.parametrize("folder", ["../outside", "/abs/path"])
def test_a_source_folder_must_stay_inside_the_raw_folder(tmp_path, folder):
    path = write_catalogue(tmp_path)
    path.write_text(entry("alpha").replace("alpha/docs", folder))
    with pytest.raises(ValueError, match="inside the raw folder"):
        load_catalogue(path)


def test_a_source_url_must_contain_the_path_placeholder(tmp_path):
    path = write_catalogue(tmp_path)
    path.write_text(entry("alpha").replace("{path}", "fixed"))
    with pytest.raises(ValueError, match="url"):
        load_catalogue(path)


def test_for_stack_picks_sources_by_their_stack_words_or_all_when_none_match(tmp_path):
    catalogue = load_catalogue(write_catalogue(tmp_path, "alpha", "beta"))
    assert catalogue.for_stack("Alpha 1.0 + something") == ["alpha"]
    assert catalogue.for_stack("nothing known") == ["alpha", "beta"]


def test_stacks_with_a_label_no_source_has_are_refused(tmp_path):
    stacks = tmp_path / "stacks.yaml"
    stacks.write_text(
        textwrap.dedent("""
        ros: [Alpha 1.0]
        isaac: Missing 9
        """)
    )
    catalogue = load_catalogue(write_catalogue(tmp_path, "alpha"))
    with pytest.raises(ValueError, match="no source has the label"):
        load_stacks(stacks, catalogue)
