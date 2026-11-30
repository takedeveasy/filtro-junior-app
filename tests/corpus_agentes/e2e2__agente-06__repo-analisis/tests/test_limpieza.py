import pandas as pd
import pytest

from src.limpieza import limpiar


@pytest.mark.parametrize("importe,esperado", [(10, 1), (-5, 0), (0, 0), (3.5, 1), (None, 0)])
def test_limpiar(importe, esperado):
    df = pd.DataFrame({"importe": [importe], "mes": [1]})
    assert len(limpiar(df)) == esperado

def test_vacio():
    assert len(limpiar(pd.DataFrame({"importe": [], "mes": []}))) == 0
