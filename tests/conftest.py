import pytest
from audit.pipeline import Auditor, train_threat_model

@pytest.fixture(scope="session")
def model(): return train_threat_model()

@pytest.fixture(scope="session")
def aud(model): return Auditor(model)
