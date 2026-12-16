from rest_framework.test import APITestCase

from config.test_helpers import DOC_GUARDIA, APITestCaseBase
from personas.models import Persona, PersonaCorreo, PersonaTelefono, Residente, Rol
from usuarios.models import Perfil

from .models import Apartamento, Parqueadero, Torre

APARTAMENTOS = "/api/infraestructura/apartamentos/"
PARQUEADEROS = "/api/infraestructura/parqueaderos/"
ASAMBLEAS = "/api/infraestructura/asambleas/"
CONFIGURACION = "/api/infraestructura/configuracion/"
TORRES = "/api/infraestructura/torres/"
GENERAR_TORRES = "/api/infraestructura/torres/generar/"


class InfraestructuraAPITests(APITestCaseBase):
    def test_ciclo_crud_de_apartamentos(self):
        respuesta = self.client.post(
            APARTAMENTOS,
            {"torre": "B", "numero_apto": "201", "doc_propietario": "1000000002"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        id_apartamento = respuesta.json()["id_apartamento"]

        detalle = f"{APARTAMENTOS}{id_apartamento}/"
        self.comprobar_get(detalle)

        respuesta = self.client.put(
            detalle,
            {"torre": "B", "numero_apto": "201", "doc_propietario": "1000000003"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        self.assertEqual(respuesta.json()["doc_propietario"], "1000000003")

        respuesta = self.client.patch(detalle, {"numero_apto": "202"}, format="json")
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        self.assertEqual(respuesta.json()["numero_apto"], "202")

        respuesta = self.client.delete(detalle)
        self.assertEqual(respuesta.status_code, 204, respuesta.content)

    def test_ciclo_crud_de_parqueaderos(self):
        respuesta = self.client.post(
            PARQUEADEROS,
            {
                "id_parqueadero": "P-100",
                "tipo_celda": "Carro",
                "estado": "Disponible",
                "id_apto_asignado": 402,
            },
            format="json",
        )
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        self.assertEqual(respuesta.json()["id_parqueadero"], "P-100")

        detalle = f"{PARQUEADEROS}P-100/"
        self.comprobar_get(detalle)

        respuesta = self.client.put(
            detalle,
            {
                "id_parqueadero": "P-100",
                "tipo_celda": "Carro",
                "estado": "Ocupado",
                "id_apto_asignado": 402,
            },
            format="json",
        )
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        self.assertEqual(respuesta.json()["estado"], "Ocupado")

        respuesta = self.client.patch(detalle, {"estado": "Disponible"}, format="json")
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        self.assertEqual(respuesta.json()["estado"], "Disponible")

        respuesta = self.client.delete(detalle)
        self.assertEqual(respuesta.status_code, 204, respuesta.content)

    def test_asambleas_responden_get(self):
        self.comprobar_get(ASAMBLEAS)

    def test_filtro_de_apartamentos_por_torre(self):
        respuesta = self.client.get(APARTAMENTOS, {"torre": "A"})
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(len(respuesta.json()["results"]), 1)

    def test_filtro_de_parqueaderos_por_estado(self):
        respuesta = self.client.get(PARQUEADEROS, {"estado": "Disponible"})
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(
            [item["id_parqueadero"] for item in respuesta.json()["results"]],
            ["P-001"],
        )

    def test_crear_actualizar_asamblea(self):
        respuesta = self.client.post(
            ASAMBLEAS,
            {
                "numero_acta": "ACT-002",
                "fecha_reunion": "2026-11-20",
                "art_referencia": "Articulo 15",
                "des_acuerdo": "Se aprueba el presupuesto",
            },
            format="json",
        )
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        id_asamblea = respuesta.json()["id_asamblea"]

        detalle = f"{ASAMBLEAS}{id_asamblea}/"
        self.comprobar_get(detalle)
        respuesta = self.client.put(
            detalle,
            {
                "numero_acta": "ACT-003",
                "fecha_reunion": "2026-11-21",
                "art_referencia": "Articulo 16",
                "des_acuerdo": "Se aprueba el cronograma",
            },
            format="json",
        )
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        self.assertEqual(respuesta.json()["numero_acta"], "ACT-003")

        respuesta = self.client.patch(
            detalle,
            {"des_acuerdo": "Se aprueba el cronograma ajustado"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        self.assertEqual(respuesta.json()["des_acuerdo"], "Se aprueba el cronograma ajustado")

        respuesta = self.client.delete(detalle)
        self.assertEqual(respuesta.status_code, 204, respuesta.content)

    def test_eliminar_apartamento_con_dependencias_devuelve_409(self):
        respuesta = self.client.delete(f"{APARTAMENTOS}402/")
        self.assertEqual(respuesta.status_code, 409, respuesta.content)


class PropietarioConsultasTests(APITestCase):
    """El portal de propietario no debe hacer más consultas por cada inquilino:
    contra Neon cada consulta cuesta ~200 ms de red."""

    DOC_PROPIETARIO = "2000000001"

    def setUp(self):
        super().setUp()
        rol = Rol.objects.create(id_rol=4, nombre_rol="Propietario")
        propietario = Persona.objects.create(
            num_documento=self.DOC_PROPIETARIO, tipo_documento="CC", primer_nombre="Laura",
            primer_apellido="Mora", segundo_apellido="Rey", id_rol=rol,
        )
        Perfil.objects.create(doc_persona=propietario, contrasenia="x", estado_perfil=True)
        apto_a = Apartamento.objects.create(id_apartamento=501, torre="C", numero_apto="501", doc_propietario_id=self.DOC_PROPIETARIO)
        apto_b = Apartamento.objects.create(id_apartamento=502, torre="C", numero_apto="502", doc_propietario_id=self.DOC_PROPIETARIO)
        inquilinos = [("2000000002", apto_a), ("2000000003", apto_a), ("2000000004", apto_b)]
        for doc, apto in inquilinos:
            persona = Persona.objects.create(
                num_documento=doc, tipo_documento="CC", primer_nombre="Inq", primer_apellido=doc[-1],
                segundo_apellido="Test", id_rol=rol,
            )
            Residente.objects.create(numero_documento=persona, id_apartamento=apto)
            PersonaTelefono.objects.create(doc_persona=persona, telefono=f"300{doc[-7:]}")
            PersonaCorreo.objects.create(doc_persona=persona, email=f"{doc}@example.com")

        perfil = Perfil.objects.select_related("doc_persona__id_rol").get(pk=self.DOC_PROPIETARIO)
        self.client.force_authenticate(user=perfil)

    def test_inquilinos_con_consultas_constantes(self):
        # residentes + teléfonos + correos, sin importar cuántos inquilinos haya
        with self.assertNumQueries(3):
            respuesta = self.client.get("/api/infraestructura/propietario/inquilinos/")
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        datos = respuesta.json()
        self.assertEqual([d["num_documento"] for d in datos], ["2000000002", "2000000003", "2000000004"])
        self.assertEqual(datos[0]["telefono"], "3000000002")
        self.assertEqual(datos[0]["correo"], "2000000002@example.com")
        self.assertEqual(datos[2]["unidad"], "Torre C - 502")

    def test_inquilinos_no_incluye_apartamentos_ajenos(self):
        respuesta = self.client.get("/api/infraestructura/propietario/inquilinos/")
        documentos = {d["num_documento"] for d in respuesta.json()}
        self.assertNotIn("1000000003", documentos)  # reside en el 402, de otro propietario

    def test_mis_apartamentos_con_consultas_constantes(self):
        # conteo de paginación + apartamentos + residentes con su persona
        with self.assertNumQueries(3):
            respuesta = self.client.get(f"{APARTAMENTOS}?doc_propietario={self.DOC_PROPIETARIO}")
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        resultados = respuesta.json()["results"]
        self.assertEqual([a["numero_apto"] for a in resultados], ["501", "502"])
        self.assertEqual(len(resultados[0]["residentes"]), 2)
        self.assertEqual(resultados[1]["residentes"][0]["nombre_completo"], "Inq 4 Test")



CONFIG_BASE = {
    "nombre_conjunto": "Conjunto Prueba",
    "nomenclatura_torre": "LETRA",
    "formato_apto": "PISO_UNIDAD",
    "digitos_unidad": 2,
    "cupos_carro": 3,
    "cupos_moto": 2,
}


class ConfiguracionConjuntoTests(APITestCaseBase):
    """Datos base: apartamento A-402, celdas P-001 (Carro) y P-002 (Moto)."""

    def configurar(self, **cambios):
        return self.client.put(CONFIGURACION, {**CONFIG_BASE, **cambios}, format="json")

    def test_sin_configurar_devuelve_404(self):
        self.assertEqual(self.client.get(CONFIGURACION).status_code, 404)

    def test_crear_configuracion_crea_celdas_faltantes(self):
        respuesta = self.configurar()
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        datos = respuesta.json()
        self.assertEqual(datos["parqueaderos"]["carro"], {"cupo": 3, "existentes": 1, "creadas": 2, "sobrantes": 0})
        self.assertEqual(datos["parqueaderos"]["moto"], {"cupo": 2, "existentes": 1, "creadas": 1, "sobrantes": 0})
        self.assertEqual(datos["celdas"], {"carro": 3, "moto": 2})
        nuevas = set(Parqueadero.objects.filter(estado="Disponible", id_apto_asignado__isnull=True)
                     .values_list("id_parqueadero", flat=True))
        self.assertTrue({"C-001", "C-002", "M-001"} <= nuevas)

        respuesta = self.client.get(CONFIGURACION)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()["nombre_conjunto"], "Conjunto Prueba")

    def test_guardar_dos_veces_no_duplica_celdas(self):
        self.configurar()
        respuesta = self.configurar()
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        self.assertEqual(respuesta.json()["parqueaderos"]["carro"]["creadas"], 0)
        self.assertEqual(Parqueadero.objects.filter(tipo_celda="Carro").count(), 3)

    def test_bajar_el_cupo_no_borra_celdas(self):
        self.configurar(cupos_carro=3)
        respuesta = self.configurar(cupos_carro=1)
        self.assertEqual(respuesta.json()["parqueaderos"]["carro"]["sobrantes"], 2)
        self.assertEqual(Parqueadero.objects.filter(tipo_celda="Carro").count(), 3)

    def test_valida_rangos_y_nombre(self):
        self.assertEqual(self.configurar(digitos_unidad=4).status_code, 400)
        self.assertEqual(self.configurar(cupos_moto=-1).status_code, 400)
        self.assertEqual(self.configurar(cupos_carro=1000).status_code, 400)
        self.assertEqual(self.configurar(nombre_conjunto="   ").status_code, 400)
        self.assertEqual(self.configurar(formato_apto="OTRO").status_code, 400)

    def test_no_cambia_nomenclatura_si_deja_torres_invalidas(self):
        self.configurar()
        self.client.post(GENERAR_TORRES, {"cantidad": 2, "num_pisos": 5, "aptos_por_piso": 4}, format="json")
        respuesta = self.configurar(nomenclatura_torre="NUMERO")
        self.assertEqual(respuesta.status_code, 400, respuesta.content)
        self.assertIn("Torre A", str(respuesta.json()))

    def test_no_cambia_formato_si_deja_apartamentos_invalidos(self):
        self.configurar()
        self.client.post(GENERAR_TORRES, {"cantidad": 1, "num_pisos": 5, "aptos_por_piso": 4}, format="json")
        respuesta = self.configurar(formato_apto="CONSECUTIVO")  # "402" no es consecutivo de 2 dígitos
        self.assertEqual(respuesta.status_code, 400, respuesta.content)
        self.assertIn("402", str(respuesta.json()))

    def test_sin_torres_registradas_valida_la_torre_de_los_apartamentos(self):
        # Caso visto en Neon: tabla `torre` vacía y apartamentos A-xxx ya creados.
        self.assertFalse(Torre.objects.exists())
        respuesta = self.configurar(nomenclatura_torre="NUMERO")
        self.assertEqual(respuesta.status_code, 400, respuesta.content)
        self.assertIn("Torre A", str(respuesta.json()))

    def test_sin_torres_registradas_valida_el_numero_de_los_apartamentos(self):
        respuesta = self.configurar(formato_apto="CONSECUTIVO")  # "402" no es consecutivo de 2 dígitos
        self.assertEqual(respuesta.status_code, 400, respuesta.content)
        self.assertIn("402", str(respuesta.json()))

    def test_sin_torres_registradas_acepta_una_configuracion_compatible(self):
        self.assertEqual(self.configurar(digitos_unidad=2).status_code, 201)
        # 402 también es válido con 1 dígito de unidad (piso 40, apto 2).
        self.assertEqual(self.configurar(digitos_unidad=1).status_code, 200)


class ConfiguracionPermisosTests(APITestCaseBase):
    DOC_USUARIO = DOC_GUARDIA

    def test_guardia_lee_pero_no_modifica(self):
        self.assertEqual(self.client.put(CONFIGURACION, CONFIG_BASE, format="json").status_code, 403)
        self.assertEqual(self.client.post(GENERAR_TORRES, {}, format="json").status_code, 403)
        self.assertEqual(self.client.get(TORRES).status_code, 200)


class TorresTests(APITestCaseBase):
    def setUp(self):
        super().setUp()
        self.client.put(CONFIGURACION, CONFIG_BASE, format="json")

    def generar(self, cantidad, num_pisos=5, aptos_por_piso=4):
        return self.client.post(
            GENERAR_TORRES,
            {"cantidad": cantidad, "num_pisos": num_pisos, "aptos_por_piso": aptos_por_piso},
            format="json",
        )

    def test_generar_crea_torres_con_la_nomenclatura(self):
        respuesta = self.generar(3)
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        self.assertEqual(respuesta.json()["creadas"], ["A", "B", "C"])
        self.assertEqual(respuesta.json()["torres"][0]["capacidad"], 20)

    def test_generar_de_nuevo_solo_agrega_las_que_faltan(self):
        self.generar(2)
        respuesta = self.generar(4, num_pisos=8)
        self.assertEqual(respuesta.json()["creadas"], ["C", "D"])
        self.assertEqual(Torre.objects.get(nombre="A").num_pisos, 5)  # no modifica las existentes

    def test_generar_rechaza_torre_que_deja_apartamentos_por_fuera(self):
        respuesta = self.generar(2, num_pisos=3)  # el A-402 está en el piso 4
        self.assertEqual(respuesta.status_code, 400, respuesta.content)
        self.assertFalse(Torre.objects.exists())

    def test_generar_valida_limites(self):
        self.assertEqual(self.generar(27).status_code, 400)  # A-Z
        self.client.put(CONFIGURACION, {**CONFIG_BASE, "digitos_unidad": 1}, format="json")
        self.assertEqual(self.generar(1, aptos_por_piso=10).status_code, 400)

    def test_crear_torre_normaliza_y_valida_nombre(self):
        respuesta = self.client.post(TORRES, {"nombre": " b ", "num_pisos": 5, "aptos_por_piso": 4}, format="json")
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        self.assertEqual(respuesta.json()["nombre"], "B")
        repetida = self.client.post(TORRES, {"nombre": "b", "num_pisos": 5, "aptos_por_piso": 4}, format="json")
        self.assertEqual(repetida.status_code, 400)
        numerica = self.client.post(TORRES, {"nombre": "3", "num_pisos": 5, "aptos_por_piso": 4}, format="json")
        self.assertEqual(numerica.status_code, 400)

    def test_no_elimina_ni_renombra_torre_con_apartamentos(self):
        self.generar(2)
        torre_a = Torre.objects.get(nombre="A")
        self.assertEqual(self.client.delete(f"{TORRES}{torre_a.pk}/").status_code, 409)
        renombrar = self.client.patch(f"{TORRES}{torre_a.pk}/", {"nombre": "C"}, format="json")
        self.assertEqual(renombrar.status_code, 400)
        torre_b = Torre.objects.get(nombre="B")
        self.assertEqual(self.client.delete(f"{TORRES}{torre_b.pk}/").status_code, 204)

    def test_torres_sin_configuracion(self):
        from .models import ConfiguracionConjunto
        ConfiguracionConjunto.objects.all().delete()
        self.assertEqual(self.generar(1).status_code, 400)


class ApartamentoConNomenclaturaTests(APITestCaseBase):
    def setUp(self):
        super().setUp()
        self.client.put(CONFIGURACION, CONFIG_BASE, format="json")
        self.client.post(GENERAR_TORRES, {"cantidad": 2, "num_pisos": 5, "aptos_por_piso": 4}, format="json")

    def crear(self, torre, numero):
        return self.client.post(
            APARTAMENTOS,
            {"torre": torre, "numero_apto": numero, "doc_propietario": "1000000002"},
            format="json",
        )

    def test_acepta_numero_valido_y_normaliza_torre(self):
        respuesta = self.crear("b", "101")
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        self.assertEqual(respuesta.json()["torre"], "B")

    def test_rechaza_numero_fuera_de_formato(self):
        respuesta = self.crear("B", "105")
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn("101", respuesta.json()["numero_apto"][0])  # el mensaje muestra un ejemplo

    def test_rechaza_torre_no_registrada(self):
        self.assertEqual(self.crear("Z", "101").status_code, 400)

    def test_rechaza_duplicado(self):
        self.assertEqual(self.crear("A", "402").status_code, 400)

    def test_cambiar_solo_el_propietario_no_revalida_ubicacion(self):
        respuesta = self.client.patch(f"{APARTAMENTOS}402/", {"doc_propietario": "1000000002"}, format="json")
        self.assertEqual(respuesta.status_code, 200, respuesta.content)


class ApartamentoSinConfiguracionTests(APITestCaseBase):
    def test_duplicado_devuelve_400_y_no_500(self):
        respuesta = self.client.post(
            APARTAMENTOS,
            {"torre": "a", "numero_apto": "402", "doc_propietario": "1000000002"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, 400, respuesta.content)
