def pytest_addoption(parser):
    parser.addoption("--live", action="store_true", help="Run tests that consume provider quota")
