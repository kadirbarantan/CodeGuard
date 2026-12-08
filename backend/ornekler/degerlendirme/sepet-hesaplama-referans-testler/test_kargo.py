from sepet.kargo import kargo_ucreti


def test_esik_altinda_ucretli():
    assert kargo_ucreti(499.99) == 39.90


def test_esikte_ucretsiz():
    assert kargo_ucreti(500.0) == 0.0
