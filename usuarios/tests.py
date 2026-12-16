from django.contrib.auth.hashers import make_password
from django.db import connection
from django.test.utils import CaptureQueriesContext

from config.test_helpers import APITestCaseBase
from personas.models import Persona, Residente, Rol
from rest_framework_simplejwt.tokens import AccessToken
from usuarios.authentication import PerfilJWTAuthentication
from usuarios.models import Perfil

URL = "/api/usuarios/perfiles/"
DOC = "TST001"
CLAVE = "ClaveSegura2026!"
CLAVE_NUEVA = "OtraClaveSegura2026!"


class PerfilCRUDTests(APITestCaseBase):
    def setUp(self):
        super().setUp()
        Persona.objects.create(
            num_documento=DOC,
            tipo_documento="CC",
            primer_nombre="Soporte",
            primer_apellido="Prueba",
            segundo_apellido="Test",
            id_rol_id=1,
        )

    def datos(self, clave=CLAVE):
        return {"doc_persona": DOC, "contrasenia": clave, "estado_perfil": True}

    def test_ciclo_completo(self):
        self.ciclo_crud(
            {
                "url": URL,
                "pk": "doc_persona",
                "crear": lambda: self.datos(),
                "actualizar": lambda pk: self.datos(CLAVE_NUEVA),
                "parchear": {"estado_perfil": False},
            }
        )

    def test_contrasenia_hasheada_en_creacion(self):
        respuesta = self.client.post(URL, self.datos(), format="json")
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        perfil = Perfil.objects.get(doc_persona=DOC)
        self.assertTrue(perfil.contrasenia.startswith("pbkdf2_"))
        self.assertNotEqual(perfil.contrasenia, CLAVE)

    def test_contrasenia_hasheada_en_actualizacion(self):
        self.client.post(URL, self.datos(), format="json")
        anterior = Perfil.objects.get(doc_persona=DOC).contrasenia
        respuesta = self.client.put(f"{URL}{DOC}/", self.datos(CLAVE_NUEVA), format="json")
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        actual = Perfil.objects.get(doc_persona=DOC).contrasenia
        self.assertNotEqual(actual, anterior)
        self.assertTrue(actual.startswith("pbkdf2_"))
        self.assertNotEqual(actual, CLAVE_NUEVA)

    def test_contrasenia_nunca_expuesta(self):
        creacion = self.client.post(URL, self.datos(), format="json")
        self.assertNotIn("contrasenia", creacion.json())
        listado = self.client.get(URL)
        for perfil in listado.json()["results"]:
            self.assertNotIn("contrasenia", perfil)
        detalle = self.client.get(f"{URL}{DOC}/")
        self.assertNotIn("contrasenia", detalle.json())

    def test_contrasenia_debil_rechazada(self):
        respuesta = self.client.post(URL, self.datos("123"), format="json")
        self.assertEqual(respuesta.status_code, 400, respuesta.content)
        self.assertIn("contrasenia", respuesta.json())

    def test_listar_activos(self):
        respuesta = self.client.get(f"{URL}activos/")
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        datos = respuesta.json()
        self.assertEqual(len(datos), 2)
        self.assertTrue(all(item["estado_perfil"] for item in datos))
        self.assertTrue(all("contrasenia" not in item for item in datos))


class LoginTests(APITestCaseBase):
    URL_LOGIN = "/api/usuarios/login/"

    def test_login_devuelve_tokens_y_datos(self):
        respuesta = self.client.post(
            self.URL_LOGIN,
            {"num_documento": "1000000001", "contrasenia": "hash-prueba-1"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        datos = respuesta.json()
        self.assertIn("access", datos)
        self.assertIn("refresh", datos)
        self.assertEqual(datos["num_documento"], "1000000001")
        self.assertEqual(datos["nombre_completo"], "Ana Lopez Gomez")
        self.assertEqual(datos["rol"], "Administrador")
        self.assertEqual(datos["rol_normalizado"], "Administrador")

    def test_login_normaliza_el_rol_guarda(self):
        rol = Rol.objects.create(nombre_rol="Guarda")
        Persona.objects.create(
            num_documento="1000000099",
            tipo_documento="CC",
            primer_nombre="Rocio",
            primer_apellido="Vega",
            segundo_apellido="Luna",
            id_rol=rol,
        )
        Perfil.objects.create(
            doc_persona_id="1000000099",
            contrasenia=make_password("ClaveSegura2026!"),
            estado_perfil=True,
        )

        respuesta = self.client.post(
            self.URL_LOGIN,
            {"num_documento": "1000000099", "contrasenia": "ClaveSegura2026!"},
            format="json",
        )

        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        datos = respuesta.json()
        self.assertEqual(datos["rol"], "Guarda")
        self.assertEqual(datos["rol_normalizado"], "Guardia")

    def _crear_propietario(self, documento, vive_en=None):
        rol = Rol.objects.get_or_create(nombre_rol="Propietario")[0]
        Persona.objects.create(
            num_documento=documento,
            tipo_documento="CC",
            primer_nombre="Marta",
            primer_apellido="Rios",
            segundo_apellido="Vela",
            id_rol=rol,
        )
        Perfil.objects.create(
            doc_persona_id=documento,
            contrasenia=make_password(CLAVE),
            estado_perfil=True,
        )
        if vive_en is not None:
            Residente.objects.create(numero_documento_id=documento, id_apartamento_id=vive_en)

    def _login(self, documento, clave=CLAVE):
        return self.client.post(
            self.URL_LOGIN,
            {"num_documento": documento, "contrasenia": clave},
            format="json",
        )

    def test_login_de_propietario_que_vive_en_su_apartamento(self):
        self._crear_propietario("1000000090", vive_en=402)

        respuesta = self._login("1000000090")

        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        datos = respuesta.json()
        self.assertEqual(datos["rol"], "Propietario")
        self.assertTrue(datos["es_residente"])
        self.assertEqual(
            datos["residencia"],
            {"id_apartamento": 402, "torre": "A", "numero_apto": "402"},
        )

    def test_login_sin_residencia(self):
        respuesta = self._login("1000000001", "hash-prueba-1")

        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        self.assertFalse(respuesta.json()["es_residente"])
        self.assertIsNone(respuesta.json()["residencia"])

    def test_la_residencia_no_agrega_consultas(self):
        self._crear_propietario("1000000090", vive_en=402)
        self._crear_propietario("1000000091")

        with CaptureQueriesContext(connection) as con_residencia:
            self._login("1000000090")
        with CaptureQueriesContext(connection) as sin_residencia:
            self._login("1000000091")

        self.assertEqual(len(con_residencia), len(sin_residencia))

    def test_login_credenciales_invalidas(self):
        respuesta = self.client.post(
            self.URL_LOGIN,
            {"num_documento": "1000000001", "contrasenia": "incorrecta"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, 401, respuesta.content)

    def test_login_perfil_inactivo(self):
        respuesta = self.client.post(
            self.URL_LOGIN,
            {"num_documento": "1000000003", "contrasenia": "hash-prueba-3"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, 403, respuesta.content)

    def test_token_de_login_resuelve_el_perfil(self):
        respuesta = self.client.post(
            self.URL_LOGIN,
            {"num_documento": "1000000001", "contrasenia": "hash-prueba-1"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        token = AccessToken(respuesta.json()["access"])
        perfil = PerfilJWTAuthentication().get_user(token)
        self.assertEqual(perfil.pk, "1000000001")
        self.assertTrue(perfil.is_authenticated)
        self.assertFalse(perfil.is_anonymous)

    def test_refresh_devuelve_access_con_rol(self):
        login = self.client.post(
            self.URL_LOGIN,
            {"num_documento": "1000000001", "contrasenia": "hash-prueba-1"},
            format="json",
        )
        self.assertEqual(login.status_code, 200, login.content)
        refresh = login.json()["refresh"]
        respuesta = self.client.post(
            "/api/token/refresh/",
            {"refresh": refresh},
            format="json",
        )
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        access = AccessToken(respuesta.json()["access"])
        self.assertEqual(access["rol"], "Administrador")

    def test_refresh_invalido_devuelve_401(self):
        respuesta = self.client.post(
            "/api/token/refresh/",
            {"refresh": "token.invalido.valor"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, 401, respuesta.content)

    def test_login_contrasena_texto_plano_devuelve_401(self):
        Persona.objects.create(
            num_documento="TST009",
            tipo_documento="CC",
            primer_nombre="Plano",
            primer_apellido="Texto",
            segundo_apellido="Prueba",
            id_rol_id=1,
        )
        Perfil.objects.create(doc_persona_id="TST009", contrasenia="texto-plano", estado_perfil=True)
        respuesta = self.client.post(
            self.URL_LOGIN,
            {"num_documento": "TST009", "contrasenia": "texto-plano"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, 401, respuesta.content)
