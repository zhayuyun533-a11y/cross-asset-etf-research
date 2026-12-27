"""Review archives preserve identity and exclude private material."""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
from zipfile import ZipFile

import pytest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('release_builder',ROOT/'tools/build_release.py')
release=importlib.util.module_from_spec(spec);spec.loader.exec_module(release)


def test_review_archive_is_deterministic_and_self_verifying(tmp_path):
    root=tmp_path/'source';root.mkdir();a=root/'one.txt';a.write_text('review material')
    first=tmp_path/'first.zip';second=tmp_path/'second.zip'
    release.deterministic_zip(first,[a],root,'research')
    release.deterministic_zip(second,[a],root,'research')
    assert first.read_bytes()==second.read_bytes()
    with ZipFile(first) as archive:
        meta=json.loads(archive.read('research/RELEASE-MANIFEST.json'))
        assert meta['published'] is False and meta['status']=='local_review_only'
        data=archive.read('research/one.txt')
        assert meta['files']['one.txt']=={'bytes':len(data),'sha256':sha256(data).hexdigest()}


def test_public_release_rejects_personal_path_and_symlink(tmp_path):
    root=tmp_path/'source';root.mkdir();a=root/'private.md';a.write_text('/'+'Users/test/private.csv')
    with pytest.raises(ValueError,match='Private absolute path'):release.checked(root,a)
    a.write_text('safe')
    link=root/'link.md';link.symlink_to(a)
    with pytest.raises(ValueError,match='Symlink'):release.checked(root,link)


def test_release_never_replaces_existing_destination(tmp_path):
    out=tmp_path/'already';out.mkdir();sentinel=out/'keep';sentinel.write_text('unchanged')
    with pytest.raises(FileExistsError):release.build(out)
    assert sentinel.read_text()=='unchanged'
