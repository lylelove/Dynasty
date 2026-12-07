import json
import os

import pytest

from dynasty.mixins.naming import NamingMixin
from dynasty.mixins.persistence import PersistenceMixin
from dynasty.mixins.harem import HaremMixin
from dynasty.models import Person
from dynasty.resources import ResourcesMixin
from dynasty.state import GameStateMixin


class PersistenceFixture(
    PersistenceMixin,
    GameStateMixin,
    ResourcesMixin,
    NamingMixin,
    HaremMixin,
):
    """The non-Qt state needed to exercise the real persistence mixin."""

    def __init__(self):
        self.init_game_state()


def make_game():
    game = PersistenceFixture()
    person = Person(1, "李承安", "M", 0, None, None, 0)
    game.people = [person]
    game.people_by_id = {person.id: person}
    game.current_emperor_pid = person.id
    game.year = 18
    game.treasury = 1234.5
    return game


def test_write_failure_does_not_destroy_existing_save(tmp_path, monkeypatch):
    target = tmp_path / "game.json"
    old_payload = {"save_version": 2, "attrs": {"year": 7}, "objs": []}
    old_bytes = json.dumps(old_payload).encode()
    target.write_bytes(old_bytes)

    def failing_dump(payload, fh, **kwargs):
        fh.write('{"partial": ')
        raise OSError("simulated disk-full write")

    monkeypatch.setattr("dynasty.mixins.persistence.json.dump", failing_dump)

    with pytest.raises(OSError, match="disk-full"):
        make_game().save_game_to_path(target)

    assert target.read_bytes() == old_bytes
    assert list(tmp_path.glob(".*.tmp")) == []


def test_replace_failure_does_not_destroy_existing_save(tmp_path, monkeypatch):
    target = tmp_path / "game.json"
    old_bytes = b'{"valid": "old"}'
    target.write_bytes(old_bytes)

    def failing_replace(*args):
        raise OSError("simulated replace failure")

    monkeypatch.setattr("dynasty.mixins.persistence.os.replace", failing_replace)

    with pytest.raises(OSError, match="replace failure"):
        make_game().save_game_to_path(target)

    assert target.read_bytes() == old_bytes
    assert list(tmp_path.glob(".*.tmp")) == []


@pytest.mark.parametrize("operation", ["flush", "fsync", "close"])
def test_flush_failure_does_not_destroy_existing_save(tmp_path, monkeypatch, operation):
    target = tmp_path / "game.json"
    old_bytes = b'{"valid": "old"}'
    target.write_bytes(old_bytes)

    def fail(*args):
        raise OSError("simulated flush failure")

    if operation == "fsync":
        monkeypatch.setattr("dynasty.mixins.persistence.os.fsync", fail)
    else:
        from dynasty.mixins import persistence
        create = persistence.tempfile.NamedTemporaryFile

        class FaultyFile:
            def __init__(self, wrapped):
                self.wrapped = wrapped

            def __getattr__(self, name):
                return getattr(self.wrapped, name)

            def __enter__(self):
                return self

            def flush(self):
                if operation == "flush":
                    fail()
                self.wrapped.flush()

            def __exit__(self, *args):
                self.wrapped.close()
                if operation == "close":
                    fail()

        monkeypatch.setattr(
            persistence.tempfile, "NamedTemporaryFile",
            lambda **kwargs: FaultyFile(create(**kwargs)),
        )

    with pytest.raises(OSError, match="flush failure"):
        make_game().save_game_to_path(target)

    assert target.read_bytes() == old_bytes
    assert list(tmp_path.glob(".*.tmp")) == []


def test_cleanup_failure_preserves_original_exception(tmp_path, monkeypatch):
    target = tmp_path / "game.json"
    target.write_text('{"valid": "old"}')

    def fail_write(*args, **kwargs):
        raise OSError("original write failure")

    def fail_unlink(*args):
        raise PermissionError("cleanup failure")

    with monkeypatch.context() as patch:
        patch.setattr("dynasty.mixins.persistence.json.dump", fail_write)
        patch.setattr("dynasty.mixins.persistence.os.unlink", fail_unlink)
        with pytest.raises(OSError, match="original write failure"):
            make_game().save_game_to_path(target)

    assert json.loads(target.read_text()) == {"valid": "old"}
    # Cleanup was intentionally denied, but only this operation's temp remains.
    remaining = list(tmp_path.glob(".*.tmp"))
    assert len(remaining) == 1
    remaining[0].unlink()


def test_bad_payload_does_not_mutate_current_game():
    current = make_game()
    before = (current.year, current.treasury, current.people[0], dict(current.people_by_id))
    payload = current.build_save_payload()
    payload["attrs"]["current_emperor_pid"] = {"__oid__": 999999}

    with pytest.raises(KeyError):
        current.apply_save_payload(payload)

    assert (current.year, current.treasury) == before[:2]
    assert current.people[0] is before[2]
    assert current.people_by_id == before[3]


def test_valid_save_load_restores_fields_aliases_and_indexes(tmp_path):
    source = make_game()
    target = tmp_path / "game.json"
    source.save_game_to_path(target)

    loaded = PersistenceFixture()
    loaded.load_game_from_path(target)

    assert (loaded.year, loaded.treasury) == (18, 1234.5)
    assert [person.id for person in loaded.people] == [1]
    assert loaded.people_by_id[1] is loaded.people[0]
    assert loaded.current_emperor_pid == 1
    assert loaded.shoufu_history is loaded.post_history["首辅"]


@pytest.mark.parametrize("damage", [
    "bad_json", "missing_attrs", "missing_objs", "attrs_list", "objects_dict",
    "dangling_root", "person_id", "post_history", "year", "treasury",
])
def test_failed_load_preserves_all_current_references(tmp_path, damage):
    current = make_game()
    current._official_name_index_cache = {"李承安": current.people[0]}
    current.timer = object()
    current.auto_run = True
    before = current.__dict__.copy()
    payload = make_game().build_save_payload()
    if damage == "missing_attrs":
        del payload["attrs"]
    elif damage == "missing_objs":
        del payload["objs"]
    elif damage == "attrs_list":
        payload["attrs"] = []
    elif damage == "objects_dict":
        payload["objs"] = {}
    elif damage == "dangling_root":
        payload["attrs"]["current_emperor_pid"] = {"__oid__": 99999}
    elif damage == "person_id":
        payload["objs"][0]["f"]["id"] = []
    elif damage == "post_history":
        payload["attrs"]["post_history"] = []
    elif damage in ("year", "treasury"):
        payload["attrs"][damage] = "not a number"
    target = tmp_path / "broken.json"
    target.write_text("{" if damage == "bad_json" else json.dumps(payload))

    with pytest.raises((ValueError, KeyError, TypeError, AttributeError)):
        current.load_game_from_path(target)

    assert current.__dict__.keys() == before.keys()
    assert all(current.__dict__[name] is value for name, value in before.items())
    assert current.year == 18
    assert current.treasury == 1234.5
    assert current.people_by_id[1] is current.people[0]


def test_fixup_exception_leaves_current_game_intact(monkeypatch):
    game = make_game()
    before = game.__dict__.copy()
    payload = game.build_save_payload()

    def fail(staged):
        staged.people.clear()
        staged.treasury = -1
        raise RuntimeError("migration failed")

    monkeypatch.setattr(PersistenceFixture, "_after_load_fixups", fail)
    with pytest.raises(RuntimeError, match="migration failed"):
        game.apply_save_payload(payload)
    assert all(game.__dict__[name] is value for name, value in before.items())
    assert len(game.people) == 1


def test_old_version_defaults_and_consort_migration():
    payload = make_game().build_save_payload()
    payload["save_version"] = 1
    del payload["attrs"]["last_fiscal_income"]
    del payload["attrs"]["consorts"]
    payload["attrs"]["consort_names"] = ["李安"]
    payload["attrs"]["post_history"] = {}
    payload["attrs"]["military_posts"] = {}
    del payload["objs"][0]["f"]["traits"]
    loaded = make_game()
    loaded.apply_save_payload(payload)
    assert loaded.last_fiscal_income == 0.0
    assert loaded.people[0].traits == []
    assert loaded.people_by_id[1] is loaded.people[0]
    assert loaded.shoufu_history is loaded.post_history["首辅"]
    assert loaded.military_posts
    assert loaded.consorts[0]["name"] == "李安"
    assert loaded.consorts[0]["surname"] == "李"


def test_relative_path_save_and_invalid_paths(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    game = make_game()
    game.save_game_to_path("relative.json")
    assert json.loads((tmp_path / "relative.json").read_text())["attrs"]["year"] == 18
    game.save_game_to_path(os.fsencode(tmp_path / "bytes.json"))
    assert json.loads((tmp_path / "bytes.json").read_text())["attrs"]["year"] == 18
    for path in ("", "missing/game.json"):
        with pytest.raises(OSError):
            game.save_game_to_path(path)
    assert list(tmp_path.glob(".*.tmp")) == []


def test_temp_creation_permission_failure_is_reported(tmp_path, monkeypatch):
    target = tmp_path / "game.json"
    target.write_bytes(b'{"old": true}')

    def fail(**kwargs):
        raise PermissionError("no write permission")

    monkeypatch.setattr("dynasty.mixins.persistence.tempfile.NamedTemporaryFile", fail)
    with pytest.raises(PermissionError):
        make_game().save_game_to_path(target)
    assert target.read_bytes() == b'{"old": true}'


def test_relative_cross_directory_symlink_save_preserves_link_and_commits_in_target_dir(
    tmp_path, monkeypatch,
):
    slots = tmp_path / "slots"
    cloud = tmp_path / "cloud"
    slots.mkdir()
    cloud.mkdir()
    target = cloud / "actual.json"
    target.write_text('{"attrs":{"year":7}}')
    alias = cloud / "alias.json"
    alias.symlink_to("actual.json")
    link = slots / "slot.json"
    link.symlink_to("../cloud/alias.json")
    original_link = os.readlink(link)

    from dynasty.mixins import persistence

    temporary_dirs = []
    replace_calls = []
    create = persistence.tempfile.NamedTemporaryFile
    replace = persistence.os.replace

    def record_temp(**kwargs):
        temporary_dirs.append(kwargs["dir"])
        return create(**kwargs)

    def record_replace(source, destination):
        replace_calls.append((source, destination))
        return replace(source, destination)

    monkeypatch.setattr(persistence.tempfile, "NamedTemporaryFile", record_temp)
    monkeypatch.setattr(persistence.os, "replace", record_replace)
    make_game().save_game_to_path(link)

    assert link.is_symlink()
    assert os.readlink(link) == original_link
    assert alias.is_symlink()
    assert os.readlink(alias) == "actual.json"
    assert json.loads(link.read_text())["attrs"]["year"] == 18
    assert json.loads(target.read_text())["attrs"]["year"] == 18
    assert len(temporary_dirs) == 1
    assert os.path.realpath(temporary_dirs[0]) == str(cloud)
    assert len(replace_calls) == 1
    assert os.path.realpath(replace_calls[0][1]) == str(target)
    assert os.path.realpath(os.path.dirname(replace_calls[0][0])) == str(cloud)
    assert list(cloud.glob(".*.tmp")) == []


def test_dangling_symlink_save_creates_referent_and_preserves_link(tmp_path):
    slots = tmp_path / "slots"
    saves = tmp_path / "saves"
    slots.mkdir()
    saves.mkdir()
    link = slots / "slot.json"
    target = saves / "new.json"
    link.symlink_to("../saves/new.json")

    make_game().save_game_to_path(link)

    assert link.is_symlink()
    assert os.readlink(link) == "../saves/new.json"
    assert target.exists()
    assert json.loads(link.read_text())["attrs"]["year"] == 18
    assert json.loads(target.read_text())["attrs"]["year"] == 18
    assert list(saves.glob(".*.tmp")) == []


def test_symlink_loop_is_rejected_without_changing_links(tmp_path):
    first = tmp_path / "first.json"
    second = tmp_path / "second.json"
    first.symlink_to("second.json")
    second.symlink_to("first.json")

    with pytest.raises(OSError):
        make_game().save_game_to_path(first)

    assert first.is_symlink() and os.readlink(first) == "second.json"
    assert second.is_symlink() and os.readlink(second) == "first.json"
    assert list(tmp_path.glob(".*.tmp")) == []


def test_symlink_write_failure_preserves_link_and_old_referent(tmp_path, monkeypatch):
    target = tmp_path / "actual.json"
    old_bytes = b'{"valid":"old"}'
    target.write_bytes(old_bytes)
    link = tmp_path / "slot.json"
    link.symlink_to("actual.json")

    def failing_dump(payload, fh, **kwargs):
        fh.write('{"partial":')
        raise OSError("simulated linked-save write failure")

    monkeypatch.setattr("dynasty.mixins.persistence.json.dump", failing_dump)
    with pytest.raises(OSError, match="linked-save write failure"):
        make_game().save_game_to_path(link)

    assert link.is_symlink()
    assert os.readlink(link) == "actual.json"
    assert target.read_bytes() == old_bytes
    assert link.read_bytes() == old_bytes
    assert list(tmp_path.glob(".*.tmp")) == []
