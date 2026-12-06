import logging

import pytest

from core import sorter


def _enable_project_protection(monkeypatch):
    monkeypatch.setattr(sorter, "get_config", lambda: {
        "extensions": {"Images_Web": [".jpg"]},
        "folder_aliases": {},
        "date_sort_categories": [],
        "name_patterns": {},
        "dedup": {},
        "ai_classification": {"enabled": False},
    })
    monkeypatch.setattr(sorter, "get_self_filenames", lambda: ["sort_log.json"])
    monkeypatch.setattr(sorter, "is_file_locked", lambda _: False)


def test_git_project_root_is_protected(tmp_path, monkeypatch):
    _enable_project_protection(monkeypatch)
    (tmp_path / ".git").mkdir()
    source = tmp_path / "photo.jpg"
    source.write_bytes(b"project asset")

    assert sorter.sort_directory(str(tmp_path), silent=True) == (0, 0, 1, 0)
    assert source.read_bytes() == b"project asset"
    assert not (tmp_path / "Images_Web").exists()


def test_folder_inside_git_project_is_protected(tmp_path, monkeypatch):
    _enable_project_protection(monkeypatch)
    project = tmp_path / "project"
    selected = project / "assets"
    (project / ".git").mkdir(parents=True)
    selected.mkdir()
    source = selected / "photo.jpg"
    source.write_bytes(b"asset")

    assert sorter.sort_directory(str(selected), silent=True) == (0, 0, 1, 0)
    assert source.read_bytes() == b"asset"
    assert not (selected / "Images_Web").exists()


@pytest.mark.parametrize("marker", ["App.sln", "package.json"])
def test_project_configuration_files_protect_folder(tmp_path, monkeypatch, marker):
    _enable_project_protection(monkeypatch)
    (tmp_path / marker).write_text("marker", encoding="utf-8")
    source = tmp_path / "photo.jpg"
    source.write_bytes(b"asset")

    assert sorter.sort_directory(str(tmp_path), silent=True) == (0, 0, 1, 0)
    assert source.read_bytes() == b"asset"


@pytest.mark.parametrize("marker", ["song.flp", "edit.prproj", "scene.blend"])
def test_creative_project_formats_protect_folder(tmp_path, monkeypatch, marker):
    _enable_project_protection(monkeypatch)
    (tmp_path / marker).write_bytes(b"project")
    source = tmp_path / "photo.jpg"
    source.write_bytes(b"asset")

    assert sorter.sort_directory(str(tmp_path), silent=True) == (0, 0, 1, 0)
    assert source.read_bytes() == b"asset"


def test_plain_photo_folder_is_not_a_project(tmp_path, monkeypatch):
    _enable_project_protection(monkeypatch)
    photo = tmp_path / "photo.jpg"
    photo.write_bytes(b"photo")

    result = sorter.sort_directory(str(tmp_path), silent=True)

    assert result[0] == 1
    assert (tmp_path / "Images_Web" / "photo.jpg").read_bytes() == b"photo"


@pytest.mark.parametrize("marker", ["README.md", "requirements.txt"])
def test_readme_or_requirements_alone_do_not_mark_a_project(tmp_path, monkeypatch, marker):
    _enable_project_protection(monkeypatch)
    (tmp_path / marker).write_text("marker", encoding="utf-8")
    photo = tmp_path / "photo.jpg"
    photo.write_bytes(b"photo")

    result = sorter.sort_directory(str(tmp_path), silent=True)

    assert result[0] >= 1
    assert result[2] == 0
    assert (tmp_path / "Images_Web" / "photo.jpg").read_bytes() == b"photo"


def test_git_file_marker_protects_folder(tmp_path, monkeypatch):
    _enable_project_protection(monkeypatch)
    (tmp_path / ".git").write_text("gitdir: ../.git/worktrees/app", encoding="utf-8")
    source = tmp_path / "photo.jpg"
    source.write_bytes(b"asset")

    assert sorter.sort_directory(str(tmp_path), silent=True) == (0, 0, 1, 0)
    assert source.read_bytes() == b"asset"


def test_project_protection_can_be_disabled(tmp_path, monkeypatch):
    config = {
        "extensions": {"Images_Web": [".jpg"]},
        "folder_aliases": {},
        "date_sort_categories": [],
        "name_patterns": {},
        "dedup": {},
        "ai_classification": {"enabled": False},
        "protect_projects": False,
    }
    monkeypatch.setattr(sorter, "get_config", lambda: config)
    monkeypatch.setattr(sorter, "get_self_filenames", lambda: ["sort_log.json"])
    monkeypatch.setattr(sorter, "is_file_locked", lambda _: False)
    (tmp_path / ".git").mkdir()
    photo = tmp_path / "photo.jpg"
    photo.write_bytes(b"photo")

    result = sorter.sort_directory(str(tmp_path), silent=True)

    assert result[0] == 1
    assert result[2] == 0
    assert (tmp_path / "Images_Web" / "photo.jpg").read_bytes() == b"photo"


@pytest.mark.parametrize("extension", [".psd", ".psb", ".ai", ".indd"])
def test_single_design_document_does_not_protect_folder(tmp_path, monkeypatch, extension):
    _enable_project_protection(monkeypatch)
    (tmp_path / f"design{extension}").write_bytes(b"design document")
    photo = tmp_path / "photo.jpg"
    photo.write_bytes(b"photo")

    result = sorter.sort_directory(str(tmp_path), silent=True)

    assert result[0] == 2
    assert result[2] == 0
    assert (tmp_path / "Images_Web" / "photo.jpg").read_bytes() == b"photo"


def test_files_next_to_project_folder_are_sorted_and_project_is_unchanged(tmp_path, monkeypatch):
    _enable_project_protection(monkeypatch)
    project = tmp_path / "my_app"
    project.mkdir()
    manifest = project / "package.json"
    manifest.write_text('{"name":"app"}', encoding="utf-8")
    project_asset = project / "keep.jpg"
    project_asset.write_bytes(b"keep inside project")
    photo = tmp_path / "photo.jpg"
    photo.write_bytes(b"ordinary photo")

    result = sorter.sort_directory(str(tmp_path), silent=True)

    assert result[0] == 1
    assert result[2] == 1
    assert (tmp_path / "Images_Web" / "photo.jpg").read_bytes() == b"ordinary photo"
    assert manifest.read_text(encoding="utf-8") == '{"name":"app"}'
    assert project_asset.read_bytes() == b"keep inside project"


def test_dry_run_reports_project_folder_without_changing_files(tmp_path, monkeypatch, caplog):
    _enable_project_protection(monkeypatch)
    project = tmp_path / "project"
    project.mkdir()
    (project / "pyproject.toml").write_text("[project]", encoding="utf-8")
    photo = tmp_path / "photo.jpg"
    photo.write_bytes(b"photo")

    with caplog.at_level(logging.INFO, logger="SmartSorterPro"):
        result = sorter.sort_directory(str(tmp_path), silent=False, dry_run=True)

    assert result[0] == 1
    assert result[2] == 1
    assert photo.read_bytes() == b"photo"
    assert not (tmp_path / "Images_Web").exists()
    assert "[АНАЛИЗ] Проектная папка пропущена" in caplog.text

def test_symlink_to_project_subdirectory_is_protected(tmp_path, monkeypatch):
    _enable_project_protection(monkeypatch)
    project = tmp_path / "real_project"
    selected = project / "assets"
    selected.mkdir(parents=True)
    (project / "pyproject.toml").write_text("[project]", encoding="utf-8")
    source = selected / "photo.jpg"
    source.write_bytes(b"keep inside project")

    alias = tmp_path / "external_alias"
    try:
        alias.symlink_to(selected, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not available")

    assert sorter.sort_directory(str(alias), silent=True) == (0, 0, 1, 0)
    assert source.read_bytes() == b"keep inside project"
    assert not (selected / "Images_Web").exists()
