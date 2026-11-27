import blueprint


def test_foundation_package_imports() -> None:
    assert blueprint.__version__ == "0.1.0"
