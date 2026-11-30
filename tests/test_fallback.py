import pytest
from unittest.mock import Mock

import nova.interprete as modulo
from nova.esquemas import Interpretacion
from nova.interprete import (
    InterpreteResiliente,
    ErrorInterpretacion
)


@pytest.fixture
def configuracion(monkeypatch):
    monkeypatch.setenv(
        'OPENROUTER_MODEL',
        'openai/gpt-4o-mini'
    )

    monkeypatch.setenv(
        'OPENROUTER_MODEL_ALT',
        'google/gemini-2.5-flash'
    )

    principal = Mock()
    alternativo = Mock()

    fabrica = Mock(
        side_effect=[principal, alternativo]
    )

    monkeypatch.setattr(
        modulo, 'Interprete', fabrica
    )

    intent = Interpretacion(
        es_pedido=True,
        acciones=[]
    )

    return principal, alternativo, fabrica, intent


def test_modelo_principal_exitoso(configuracion):
    principal, alternativo, fabrica, intent = configuracion

    principal.return_value = (
        intent,
        {'intentos': 1}
    )

    servicio = InterpreteResiliente()
    resultado, stats = servicio(None, None)

    assert resultado == intent
    assert stats['fallback_usado'] is False
    assert fabrica.call_count == 1
    alternativo.assert_not_called()


def test_fallback_por_timeout(configuracion):
    principal, alternativo, fabrica, intent = configuracion

    principal.side_effect = TimeoutError(
        'Timeout simulado'
    )

    alternativo.return_value = (
        intent,
        {'intentos': 1}
    )

    servicio = InterpreteResiliente()
    resultado, stats = servicio(None, None)

    assert resultado == intent
    assert stats['fallback_usado'] is True
    assert stats['modelo'] == 'google/gemini-2.5-flash'
    assert stats['error_principal'] == 'TimeoutError'
    assert stats['intentos'] == 2
    assert stats['cost_usd'] is None
    assert fabrica.call_count == 2


def test_fallback_acumula_consumo(configuracion):
    principal, alternativo, fabrica, intent = configuracion

    principal.side_effect = ErrorInterpretacion(
        'JSON invalido',
        {
            'input_tokens': 100,
            'output_tokens': 20,
            'cost_usd': 0.001,
            'intentos': 2
        }
    )

    alternativo.return_value = (
        intent,
        {
            'input_tokens': 150,
            'output_tokens': 30,
            'cost_usd': 0.002,
            'intentos': 1
        }
    )

    servicio = InterpreteResiliente()
    resultado, stats = servicio(None, None)

    assert resultado == intent
    assert stats['fallback_usado'] is True
    assert stats['input_tokens'] == 250
    assert stats['output_tokens'] == 50
    assert stats['cost_usd'] == pytest.approx(0.003)
    assert stats['intentos'] == 3


def test_ambos_modelos_fallan(configuracion):
    principal, alternativo, fabrica, intent = configuracion

    principal.side_effect = TimeoutError()
    alternativo.side_effect = RuntimeError()

    servicio = InterpreteResiliente()

    with pytest.raises(ErrorInterpretacion) as error:
        servicio(None, None)

    stats = error.value.stats

    assert stats['fallback_usado'] is True
    assert stats['error_principal'] == 'TimeoutError'
    assert stats['error_alternativo'] == 'RuntimeError'


def test_sin_modelo_alternativo(configuracion):
    principal, alternativo, fabrica, intent = configuracion

    principal.side_effect = TimeoutError()

    servicio = InterpreteResiliente(modelo_alt='')

    with pytest.raises(ErrorInterpretacion) as error:
        servicio(None, None)

    assert error.value.stats['fallback_usado'] is False
    assert fabrica.call_count == 1
    alternativo.assert_not_called()
