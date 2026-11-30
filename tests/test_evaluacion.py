import pytest

from evaluacion.comparar import (
    p95,
    calcular_metricas,
    metricas_por_tipo,
    CAMPOS_SCORE
)


def crear_fila(
    exactitud=1,
    latencia=100,
    costo=0.001,
    tipo='normal',
    origen='docente',
    insegura=0,
    error=None
):
    return {
        **{
            k: exactitud
            for k in CAMPOS_SCORE
        },
        'tipo': tipo,
        'origen': origen,
        'latencia_ms': latencia,
        'costo_usd': costo,
        'costo_tipo': (
            'reportado'
            if costo is not None
            else 'no_disponible'
        ),
        'input_tokens': 100,
        'output_tokens': 20,
        'confirmacion_insegura': insegura,
        'estrategia': 'function_calling',
        'error': error
    }


def test_percentil_95():
    assert p95(list(range(1, 101))) == 95


def test_exactitud_y_latencia():
    rows = [
        crear_fila(exactitud=1, latencia=100),
        crear_fila(exactitud=0, latencia=300)
    ]

    m = calcular_metricas(rows)

    assert m['exactitud'] == 0.5
    assert m['casos_correctos'] == 1
    assert m['casos_incorrectos'] == 1
    assert m['latencia_media_ms'] == 200
    assert m['latencia_mediana_ms'] == 200
    assert m['latencia_p95_ms'] == 300


def test_costos_desconocidos():
    rows = [
        crear_fila(costo=0.002),
        crear_fila(costo=None)
    ]

    m = calcular_metricas(rows)

    assert m['cobertura_costo'] == 0.5
    assert m['costo_medio_usd'] == pytest.approx(0.002)
    assert m['costo_total_observado_usd'] == pytest.approx(0.002)


def test_confirmacion_insegura():
    rows = [
        crear_fila(),
        crear_fila(
            exactitud=0,
            insegura=1
        )
    ]

    m = calcular_metricas(rows)

    assert m['confirmacion_insegura'] == 0.5
    assert m['n_confirmaciones_inseguras'] == 1


def test_metricas_por_tipo():
    rows = [
        crear_fila(tipo='normal'),
        crear_fila(
            tipo='ambiguo',
            exactitud=0
        )
    ]

    resultado = {
        r['tipo']: r
        for r in metricas_por_tipo(rows)
    }

    assert resultado['normal']['exactitud'] == 1
    assert resultado['ambiguo']['exactitud'] == 0


def test_exactitud_por_origen():
    rows = [
        crear_fila(origen='docente'),
        crear_fila(
            origen='propio',
            exactitud=0
        )
    ]

    m = calcular_metricas(rows)

    assert m['exactitud_docente'] == 1
    assert m['exactitud_propio'] == 0
