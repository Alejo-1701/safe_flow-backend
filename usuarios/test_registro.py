from unittest import mock

from django.contrib.auth.hashers import check_password

from config.test_helpers import DOC_GUARDIA, APITestCaseBase
from infraestructura.models import Apartamento, ConfiguracionConjunto, Torre
from personas.models import (
    Administrador,
    GuardiaSeguridad,
    Persona,
    PersonaCorreo,
    PersonaTelefono,
    Residente,
    Rol,
)
from usuarios.models import Perfil

URL = "/api/usuarios/registro/"
CLAVE = "ClaveSegura2026!"


def datos(rol, **extra):
    return {
        "rol": rol,
        "num_documento": "3000000001",
        "primer_nombre": " Sofia ",
        "primer_apellido": "Rios",
        "segundo_apellido": "Vela",
        "telefono": "3001234567",
        "email": "sofia@example.com",
        "contrasenia": CLAVE,
        **extra,
    }


class RegistroUsuarioTests(APITestCaseBase):
    """Datos base: apartamento 402 de la Torre A (dueño 1000000001), empresa 900123456."""

    def setUp(self):
        super().setUp()
        Rol.objects.create(id_rol=4, nombre_rol="Propietario")

    def registrar(self, **kwargs):
        return self.client.post(URL, kwargs, format="json")

    def test_registra_vigilante_completo(self):
        respuesta = self.registrar(**datos("GUARDA", nit_empresa="900123456"))
        self.assertEqual(respuesta.status_code, 201, respuesta.content)

        persona = Persona.objects.get(pk="3000000001")
        self.assertEqual(persona.primer_nombre, "Sofia")  # recortado
        self.assertEqual(persona.nit_empresa_id, "900123456")
        self.assertEqual(GuardiaSeguridad.objects.get(pk="3000000001").empresa, "Seguridad Integral SA")
        perfil = Perfil.objects.get(pk="3000000001")
        self.assertTrue(check_password(CLAVE, perfil.contrasenia))
        self.assertTrue(PersonaTelefono.objects.filter(doc_persona_id="3000000001", telefono="3001234567").exists())
        self.assertTrue(PersonaCorreo.objects.filter(doc_persona_id="3000000001").exists())
        self.assertNotIn("contrasenia", respuesta.json())

    def test_registra_residente_en_su_apartamento(self):
        respuesta = self.registrar(**datos("RESIDENTE", id_apartamento=402))
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        self.assertEqual(Residente.objects.get(pk="3000000001").id_apartamento_id, 402)
        self.assertEqual(respuesta.json()["reside_en"]["numero_apto"], "402")

    def test_registra_administrador(self):
        respuesta = self.registrar(**datos("ADMINISTRADOR"))
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        self.assertTrue(Administrador.objects.filter(pk="3000000001").exists())

    def test_propietario_que_tambien_reside(self):
        respuesta = self.registrar(**datos("PROPIETARIO", apartamentos=[
            {"torre": "B", "numero_apto": "101", "reside": True},
            {"torre": "B", "numero_apto": "102"},
        ]))
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        cuerpo = respuesta.json()
        self.assertEqual(cuerpo["rol"], "Propietario")
        self.assertEqual([a["accion"] for a in cuerpo["apartamentos"]], ["creado", "creado"])
        self.assertEqual(Apartamento.objects.filter(doc_propietario_id="3000000001").count(), 2)
        residente = Residente.objects.get(pk="3000000001")
        self.assertEqual(residente.id_apartamento.numero_apto, "101")

    def test_propietario_sin_residir_no_queda_como_residente(self):
        self.registrar(**datos("PROPIETARIO", apartamentos=[{"torre": "B", "numero_apto": "101"}]))
        self.assertFalse(Residente.objects.filter(pk="3000000001").exists())

    def test_propietario_de_apartamento_existente_lo_transfiere(self):
        respuesta = self.registrar(**datos("PROPIETARIO", apartamentos=[{"torre": "a", "numero_apto": "402"}]))
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        apto = respuesta.json()["apartamentos"][0]
        self.assertEqual((apto["accion"], apto["propietario_anterior"]), ("transferido", "1000000001"))
        self.assertEqual(Apartamento.objects.get(pk=402).doc_propietario_id, "3000000001")
        self.assertEqual(Apartamento.objects.count(), 1)  # no se duplicó

    def test_validaciones_por_rol(self):
        casos = {
            "vigilante sin empresa": datos("GUARDA"),
            "vigilante con empresa inexistente": datos("GUARDA", nit_empresa="999"),
            "residente sin apartamento": datos("RESIDENTE"),
            "residente con apartamento inexistente": datos("RESIDENTE", id_apartamento=999),
            "propietario sin apartamentos": datos("PROPIETARIO"),
            "propietario que vive en dos": datos("PROPIETARIO", apartamentos=[
                {"torre": "B", "numero_apto": "101", "reside": True},
                {"torre": "B", "numero_apto": "102", "reside": True},
            ]),
            "apartamento repetido": datos("PROPIETARIO", apartamentos=[
                {"torre": "B", "numero_apto": "101"}, {"torre": "b", "numero_apto": "101"},
            ]),
            "documento con letras": datos("ADMINISTRADOR", num_documento="ABC123"),
            "documento ya registrado": datos("ADMINISTRADOR", num_documento="1000000002"),
            "contraseña débil": datos("ADMINISTRADOR", contrasenia="12345678"),
            "teléfono inválido": datos("ADMINISTRADOR", telefono="abc"),
            "rol inexistente en la lista": datos("VISITANTE"),
        }
        for nombre, cuerpo in casos.items():
            with self.subTest(nombre):
                respuesta = self.client.post(URL, cuerpo, format="json")
                self.assertEqual(respuesta.status_code, 400, respuesta.content)
        self.assertFalse(Persona.objects.filter(pk="3000000001").exists())

    def test_si_falla_un_paso_no_queda_nada(self):
        with mock.patch("usuarios.registro.Residente.objects.create", side_effect=RuntimeError("falla")):
            with self.assertRaises(RuntimeError):
                self.registrar(**datos("RESIDENTE", id_apartamento=402))
        self.assertFalse(Persona.objects.filter(pk="3000000001").exists())
        self.assertFalse(Perfil.objects.filter(pk="3000000001").exists())
        self.assertFalse(PersonaTelefono.objects.filter(doc_persona_id="3000000001").exists())


class RegistroConNomenclaturaTests(APITestCaseBase):
    def setUp(self):
        super().setUp()
        Rol.objects.create(id_rol=4, nombre_rol="Propietario")
        ConfiguracionConjunto.objects.create(
            nombre_conjunto="Prueba", nomenclatura_torre="LETRA", formato_apto="PISO_UNIDAD", digitos_unidad=2
        )
        Torre.objects.create(nombre="A", num_pisos=5, aptos_por_piso=4)

    def test_valida_apartamentos_del_propietario_con_la_nomenclatura(self):
        malo = self.client.post(URL, datos("PROPIETARIO", apartamentos=[{"torre": "A", "numero_apto": "105"}]), format="json")
        self.assertEqual(malo.status_code, 400)
        self.assertIn("Apartamento 1", str(malo.json()))
        sin_torre = self.client.post(URL, datos("PROPIETARIO", apartamentos=[{"torre": "Z", "numero_apto": "101"}]), format="json")
        self.assertEqual(sin_torre.status_code, 400)
        bueno = self.client.post(URL, datos("PROPIETARIO", apartamentos=[{"torre": "a", "numero_apto": "104"}]), format="json")
        self.assertEqual(bueno.status_code, 201, bueno.content)
        self.assertEqual(bueno.json()["apartamentos"][0]["torre"], "A")


class RegistroPermisosTests(APITestCaseBase):
    DOC_USUARIO = DOC_GUARDIA

    def test_solo_el_administrador_registra(self):
        respuesta = self.client.post(URL, datos("ADMINISTRADOR"), format="json")
        self.assertEqual(respuesta.status_code, 403)
        self.assertFalse(Persona.objects.filter(pk="3000000001").exists())
