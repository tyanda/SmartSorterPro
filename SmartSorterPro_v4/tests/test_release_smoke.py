from utils.smoke_test import run_smoke_test


def test_release_smoke_test_imports_application_modules(capsys):
    assert run_smoke_test() == 0
    assert "SMARTSORTERPRO_SMOKE_TEST_OK" in capsys.readouterr().out
