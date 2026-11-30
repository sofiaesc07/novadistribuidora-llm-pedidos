import pytest

from nova.catalogo import Catalogo


@pytest.fixture
def catalogo():
    productos = [
        {
            'sku': 'P02',
            'nombre': 'Shampoo Brisa sobre 10 ml',
            'presentacion': '10 ml'
        },
        {
            'sku': 'A06',
            'nombre': 'Aceite Girasol Dorado 750 ml',
            'presentacion': '750 ml'
        },
        {
            'sku': 'A07',
            'nombre': 'Aceite Palma Real 750 ml',
            'presentacion': '750 ml'
        }
    ]

    sinonimos = [
        {'sku': 'A06', 'alias': 'aceite dorado'},
        {'sku': 'A07', 'alias': 'aceite palma real'}
    ]

    return Catalogo(
        productos,
        sinonimos,
        [],
        [],
        []
    )


def test_recuperar_error_ortografico(catalogo):
    resultado = catalogo.verificar_ambiguedad(
        'shampoo birsa sobre 10 ml',
        ['P02'],
        ['5 shampoo birsa sobre 10 ml']
    )

    assert resultado == ['P02']


def test_producto_inexistente(catalogo):
    resultado = catalogo.resolver(
        'computadora portatil',
        ['P02']
    )

    assert resultado == []


def test_producto_generico_ambiguo(catalogo):
    resultado = catalogo.verificar_ambiguedad(
        'Aceite Girasol Dorado 750 ml',
        ['A06'],
        ['Una caja de aceite']
    )

    assert resultado == ['A06', 'A07']


def test_producto_especifico(catalogo):
    resultado = catalogo.verificar_ambiguedad(
        'aceite dorado',
        ['A06'],
        ['Una caja de aceite dorado']
    )

    assert resultado == ['A06']


def test_dos_marcas_en_mismo_pedido(catalogo):
    mensajes = [
        'Una caja de aceite dorado y una caja de aceite palma real'
    ]

    assert catalogo.verificar_ambiguedad(
        'aceite dorado',
        ['A06'],
        mensajes
    ) == ['A06']

    assert catalogo.verificar_ambiguedad(
        'aceite palma real',
        ['A07'],
        mensajes
    ) == ['A07']
