from django.test import SimpleTestCase

from infraestructura import nomenclatura as nom


class NombreTorreTests(SimpleTestCase):
    def test_por_letra_y_por_numero(self):
        self.assertEqual(nom.nombre_torre(1, nom.LETRA), "A")
        self.assertEqual(nom.nombre_torre(26, nom.LETRA), "Z")
        self.assertEqual(nom.nombre_torre(1, nom.NUMERO), "1")
        self.assertEqual(nom.nombre_torre(12, nom.NUMERO), "12")

    def test_fuera_de_rango(self):
        with self.assertRaises(ValueError):
            nom.nombre_torre(27, nom.LETRA)
        with self.assertRaises(ValueError):
            nom.nombre_torre(0, nom.NUMERO)

    def test_validacion_de_nombre(self):
        self.assertTrue(nom.nombre_torre_valido("B", nom.LETRA))
        self.assertFalse(nom.nombre_torre_valido("1", nom.LETRA))
        self.assertFalse(nom.nombre_torre_valido("b", nom.LETRA))  # se normaliza antes, en la API
        self.assertTrue(nom.nombre_torre_valido("10", nom.NUMERO))
        self.assertFalse(nom.nombre_torre_valido("0", nom.NUMERO))
        self.assertFalse(nom.nombre_torre_valido("A", nom.NUMERO))


class FormatoApartamentoTests(SimpleTestCase):
    def test_piso_unidad(self):
        formatear = lambda piso, unidad: nom.formatear_apto(  # noqa: E731
            piso, unidad, formato=nom.PISO_UNIDAD, digitos=2, aptos_por_piso=4
        )
        self.assertEqual(formatear(1, 1), "101")
        self.assertEqual(formatear(4, 3), "403")
        self.assertEqual(formatear(12, 4), "1204")

    def test_consecutivo(self):
        formatear = lambda piso, unidad: nom.formatear_apto(  # noqa: E731
            piso, unidad, formato=nom.CONSECUTIVO, digitos=2, aptos_por_piso=4
        )
        self.assertEqual(formatear(1, 1), "01")
        self.assertEqual(formatear(2, 1), "05")
        self.assertEqual(formatear(3, 4), "12")

    def test_ubicar_es_inverso_de_formatear(self):
        for formato in (nom.PISO_UNIDAD, nom.CONSECUTIVO):
            for piso in range(1, 6):
                for unidad in range(1, 5):
                    numero = nom.formatear_apto(piso, unidad, formato=formato, digitos=2, aptos_por_piso=4)
                    ubicado = nom.ubicar_apto(numero, formato=formato, digitos=2, num_pisos=5, aptos_por_piso=4)
                    self.assertEqual(ubicado, (piso, unidad), f"{formato} {numero}")

    def test_ubicar_rechaza_numeros_fuera_de_la_torre(self):
        kwargs = {"formato": nom.PISO_UNIDAD, "digitos": 2, "num_pisos": 5, "aptos_por_piso": 4}
        self.assertIsNone(nom.ubicar_apto("105", **kwargs))   # unidad 5 > 4 por piso
        self.assertIsNone(nom.ubicar_apto("601", **kwargs))   # piso 6 > 5 pisos
        self.assertIsNone(nom.ubicar_apto("100", **kwargs))   # unidad 0
        self.assertIsNone(nom.ubicar_apto("01", **kwargs))    # le falta el piso
        self.assertIsNone(nom.ubicar_apto("1O1", **kwargs))   # letra O, no cero
        kwargs["formato"] = nom.CONSECUTIVO
        self.assertIsNone(nom.ubicar_apto("21", **kwargs))    # 5 x 4 = 20 apartamentos
        self.assertIsNone(nom.ubicar_apto("00", **kwargs))
        self.assertIsNone(nom.ubicar_apto("1", **kwargs))     # debe tener 2 dígitos
        self.assertEqual(nom.ubicar_apto("20", **kwargs), (5, 4))

    def test_capacidad(self):
        self.assertIsNone(nom.error_capacidad(nom.PISO_UNIDAD, 2, 30, 99))
        self.assertIsNotNone(nom.error_capacidad(nom.PISO_UNIDAD, 1, 5, 10))
        self.assertIsNone(nom.error_capacidad(nom.CONSECUTIVO, 2, 10, 9))
        self.assertIsNotNone(nom.error_capacidad(nom.CONSECUTIVO, 2, 10, 10))  # 100 > 99
