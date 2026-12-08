from utils.version import get_app_version


def test_application_version_matches_repository_version():
    assert get_app_version() == "4.2.0"
