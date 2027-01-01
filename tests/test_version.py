import mdv


def test_version_comes_from_the_package_metadata():
    assert mdv.__version__.count(".") == 2
