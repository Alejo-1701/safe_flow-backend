import inspect
from datetime import date

from django.apps import apps
from django.db import connection, models
from django.test import SimpleTestCase
from django.urls import NoReverseMatch, reverse
from rest_framework import serializers

from accesos import serializers as accesos_serializers
from comun import serializers as comun_serializers
from config.test_helpers import (
    APITestCaseBase,
    APITestCaseGuardia,
    APITestCaseResidente,
    RUTAS_LISTADO,
)
from financiero import serializers as financiero_serializers
from infraestructura import serializers as infraestructura_serializers
from novedades import serializers as novedades_serializers
from personas import serializers as personas_serializers
from usuarios import serializers as usuarios_serializers
from vehiculos import serializers as vehiculos_serializers
from visitas import serializers as visitas_serializers

from accesos.models import RegistroAcceso, Turno
from comun.models import Notificacion
from financiero.models import Pago, Recaudo, Tarifa
from infraestructura.models import Apartamento, Parqueadero
from novedades.models import Solicitud
from personas.models import Persona
from vehiculos.models import Vehiculo
from visitas.models import AutorizacionVisita

APPS = (
    "accesos",
    "comun",
    "financiero",
    "infraestructura",
    "novedades",
    "personas",
    "usuarios",
    "vehiculos",
    "visitas",
)

TABLAS = {
    "administrador",
    "apartamento",
    "asamblea_copropietarios",
    "autorizacion_visita",
    "configuracion_conjunto",
    "empresa_vigilancia",
    "guardia_seguridad",
    "incidentes",
    "notificacion",
    "notificacion_estados",
    "pago",
    "parqueadero",
    "perfil",
    "persona_correo",
    "persona_telefonos",
    "personas",
    "recaudo",
    "registro_acceso",
    "residente",
    "roles",
    "solicitud",
    "tarifa",
    "torre",
    "turno",
    "vehiculos",
}

MODULOS_SERIALIZERS = (
    accesos_serializers,
    comun_serializers,
    financiero_serializers,
    infraestructura_serializers,
    novedades_serializers,
    personas_serializers,
    usuarios_serializers,
    vehiculos_serializers,
    visitas_serializers,
)

NOMBRES_API_ROOT = (
    "accesos-api-root",
    "comun-api-root",
    "financiero-api-root",
    "infraestructura-api-root",
    "novedades-api-root",
    "personas-api-root",
    "usuarios-api-root",
    "vehiculos-api-root",
    "visitas-api-root",
)


class SuperficieAPITests(APITestCaseBase):
    def test_admin_no_esta_disponible(self):
        respuesta = self.client.get("/admin/")
        self.assertEqual(respuesta.status_code, 404)

    def test_endpoints_protegidos_requieren_autenticacion(self):
        self.client.force_authenticate(user=None)
        respuesta = self.client.get("/api/vehiculos/")
        self.assertEqual(respuesta.status_code, 401, respuesta.content)

    def test_endpoints_publicos_sin_autenticacion(self):
        self.client.force_authenticate(user=None)
        for ruta in ("/api/schema/", "/api/docs/", "/api/token/refresh/"):
            with self.subTest(ruta=ruta):
                metodo = self.client.post if ruta.endswith("refresh/") else self.client.get
                respuesta = metodo(ruta, data={} if ruta.endswith("refresh/") else None, format="json")
                self.assertNotEqual(respuesta.status_code, 401, respuesta.content)

    def test_token_invalido_devuelve_401(self):
        self.client.force_authenticate(user=None)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer token.invalido")
        respuesta = self.client.get("/api/vehiculos/")
        self.assertEqual(respuesta.status_code, 401, respuesta.content)

    def test_rutas_declaradas_responden_get(self):
        for ruta in RUTAS_LISTADO:
            with self.subTest(ruta=ruta):
                respuesta = self.client.get(ruta)
                self.assertEqual(respuesta.status_code, 200, respuesta.content)

    def test_matriz_de_metodos_por_recurso(self):
        casos = [
            ("/api/vehiculos/", {"get", "post", "put", "patch", "delete"}, set()),
            ("/api/comun/notificaciones/", {"get", "post", "put", "patch", "delete"}, set()),
            ("/api/comun/notificacion-estados/", {"get", "post", "put", "patch", "delete"}, set()),
            ("/api/usuarios/perfiles/", {"get", "post", "put", "patch", "delete"}, set()),
            ("/api/personas/roles/", {"get", "post", "put", "patch", "delete"}, set()),
            ("/api/personas/empresas/", {"get", "post", "put", "patch", "delete"}, set()),
            ("/api/personas/personas/", {"get", "post", "put", "patch", "delete"}, set()),
            ("/api/personas/administradores/", {"get", "post", "put", "patch", "delete"}, set()),
            ("/api/personas/guardias/", {"get", "post", "put", "patch", "delete"}, set()),
            ("/api/personas/residentes/", {"get", "post", "put", "patch", "delete"}, set()),
            ("/api/infraestructura/apartamentos/", {"get", "post", "put", "patch", "delete"}, set()),
            ("/api/infraestructura/parqueaderos/", {"get", "post", "put", "patch", "delete"}, set()),
            ("/api/infraestructura/asambleas/", {"get", "post", "put", "patch", "delete"}, set()),
            ("/api/visitas/autorizaciones/", {"get", "post", "put", "patch", "delete"}, set()),
            ("/api/financiero/tarifas/", {"get", "post", "put", "patch", "delete"}, set()),
            ("/api/accesos/turnos/", {"get", "post", "patch"}, {"put", "delete"}),
            ("/api/accesos/registros-acceso/", {"get", "post", "patch"}, {"put", "delete"}),
            ("/api/novedades/solicitudes/", {"get", "post", "patch"}, {"put", "delete"}),
            ("/api/novedades/incidentes/", {"get", "post"}, {"put", "patch", "delete"}),
            ("/api/financiero/pagos/", {"get", "post"}, {"put", "patch", "delete"}),
            ("/api/financiero/recaudos/", {"get", "post"}, {"put", "patch", "delete"}),
            ("/api/personas/telefonos/", {"get", "post"}, {"put", "patch", "delete"}),
            ("/api/personas/correos/", {"get", "post"}, {"put", "patch", "delete"}),
        ]
        self.assertEqual(len(casos), len(RUTAS_LISTADO))
        for ruta, _permitidos, denegados in casos:
            for metodo in denegados:
                with self.subTest(ruta=ruta, metodo=metodo):
                    respuesta = getattr(self.client, metodo)(ruta, data={}, format="json")
                    self.assertEqual(respuesta.status_code, 405, respuesta.content)

    def test_detalle_inexistente_devuelve_404(self):
        respuesta = self.client.get("/api/accesos/turnos/9999999999/")
        self.assertEqual(respuesta.status_code, 404)

    def test_contrasenia_no_aparece_en_listado_de_perfiles(self):
        respuesta = self.client.get("/api/usuarios/perfiles/")
        self.assertEqual(respuesta.status_code, 200)
        for perfil in respuesta.json()["results"]:
            self.assertNotIn("contrasenia", perfil)


class PermisosGuardiaTests(APITestCaseGuardia):
    def test_guardia_accede_a_recursos_operativos(self):
        for ruta in (
            "/api/accesos/turnos/",
            "/api/accesos/registros-acceso/",
            "/api/visitas/autorizaciones/",
            "/api/novedades/incidentes/",
            "/api/vehiculos/",
            "/api/infraestructura/parqueaderos/",
            "/api/financiero/pagos/",
        ):
            with self.subTest(ruta=ruta):
                self.assertEqual(self.client.get(ruta).status_code, 200)

    def test_guardia_no_accede_a_personas_financiero_ni_perfiles(self):
        for ruta in (
            "/api/personas/personas/",
            "/api/personas/roles/",
            "/api/usuarios/perfiles/",
            "/api/financiero/tarifas/",
            "/api/infraestructura/asambleas/",
        ):
            with self.subTest(ruta=ruta):
                self.assertEqual(self.client.get(ruta).status_code, 403)

    def test_guardia_solo_lee_pagos_y_puede_arquear(self):
        respuesta = self.client.post("/api/financiero/pagos/", {}, format="json")
        self.assertEqual(respuesta.status_code, 403)

    def test_guardia_no_escribe_vehiculos_ni_apartamentos(self):
        self.assertEqual(self.client.delete("/api/vehiculos/ABC123/").status_code, 403)
        respuesta = self.client.post(
            "/api/infraestructura/apartamentos/",
            {"torre": "Z", "numero_apto": "999", "doc_propietario": "1000000002"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, 403)


class PermisosResidenteTests(APITestCaseResidente):
    def _vehiculo_ajeno(self):
        return Vehiculo.objects.create(
            placa="XYZ999",
            numero_chasis="CHS-XYZ",
            tipo="Carro",
            linea="Otra",
            modelo=2020,
            cilindraje=1000,
            color="Negro",
            servicio="Particular",
            clase_vehiculo="Automovil",
            doc_propietario_id="1000000001",
        )

    def test_residente_solo_lista_sus_vehiculos(self):
        ajeno = self._vehiculo_ajeno()
        respuesta = self.client.get("/api/vehiculos/")
        self.assertEqual(respuesta.status_code, 200)
        placas = [vehiculo["placa"] for vehiculo in respuesta.json()["results"]]
        self.assertEqual(placas, ["ABC123"])
        self.assertEqual(self.client.get("/api/vehiculos/ABC123/").status_code, 200)
        self.assertEqual(
            self.client.get(f"/api/vehiculos/{ajeno.placa}/").status_code, 404
        )

    def test_residente_no_crea_vehiculo_ajeno(self):
        respuesta = self.client.post(
            "/api/vehiculos/",
            {
                "placa": "NEW999",
                "numero_chasis": "CHS-NEW",
                "tipo": "Carro",
                "linea": "Nueva",
                "modelo": 2024,
                "cilindraje": 1200,
                "color": "Gris",
                "servicio": "Particular",
                "clase_vehiculo": "Automovil",
                "doc_propietario": "1000000001",
            },
            format="json",
        )
        self.assertEqual(respuesta.status_code, 403, respuesta.content)

    def test_residente_crea_vehiculo_sin_propietario(self):
        respuesta = self.client.post(
            "/api/vehiculos/",
            {
                "placa": "NEW123",
                "numero_chasis": "CHS-NEW123",
                "tipo": "Carro",
                "linea": "Nueva",
                "modelo": 2024,
                "cilindraje": 1200,
                "color": "Gris",
                "servicio": "Particular",
                "clase_vehiculo": "Automovil",
            },
            format="json",
        )
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        self.assertEqual(respuesta.json()["doc_propietario"], "1000000003")

    def test_residente_solo_ve_su_apartamento(self):
        Apartamento.objects.create(
            id_apartamento=401,
            torre="B",
            numero_apto="401",
            doc_propietario_id="1000000001",
        )
        respuesta = self.client.get("/api/infraestructura/apartamentos/")
        self.assertEqual(respuesta.status_code, 200)
        ids = [apto["id_apartamento"] for apto in respuesta.json()["results"]]
        self.assertEqual(ids, [402])

    def test_residente_solo_ve_parqueaderos_de_su_apartamento(self):
        respuesta = self.client.get("/api/infraestructura/parqueaderos/")
        self.assertEqual(respuesta.status_code, 200)
        ids = [celda["id_parqueadero"] for celda in respuesta.json()["results"]]
        self.assertEqual(ids, ["P-001"])

    def test_residente_solo_ve_sus_solicitudes(self):
        Solicitud.objects.create(
            doc_persona_id="1000000001", descripcion="Solicitud ajena"
        )
        respuesta = self.client.get("/api/novedades/solicitudes/")
        self.assertEqual(respuesta.status_code, 200)
        ids = [solicitud["id_solicitud"] for solicitud in respuesta.json()["results"]]
        self.assertEqual(ids, [1])
        self.assertEqual(self.client.get("/api/novedades/solicitudes/1/").status_code, 200)

    def test_residente_no_cambia_estado_de_solicitud(self):
        respuesta = self.client.patch(
            "/api/novedades/solicitudes/1/cambiar-estado/",
            {"estado_solicitud": "Aprobada"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, 403, respuesta.content)

    def test_residente_crea_solicitud_propia(self):
        respuesta = self.client.post(
            "/api/novedades/solicitudes/",
            {"descripcion": "Nueva solicitud"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        self.assertEqual(respuesta.json()["doc_persona"], "1000000003")

    def test_residente_no_accede_a_personas_ni_incidentes(self):
        self.assertEqual(self.client.get("/api/personas/personas/").status_code, 403)
        self.assertEqual(self.client.get("/api/novedades/incidentes/").status_code, 403)

    def test_residente_solo_ve_sus_notificaciones(self):
        Notificacion.objects.create(
            tipo="Prueba",
            mensaje="Notificacion ajena",
            numero_documento_id="1000000001",
        )
        respuesta = self.client.get("/api/comun/notificaciones/")
        self.assertEqual(respuesta.status_code, 200)
        ids = [
            notificacion["id_notificacion"]
            for notificacion in respuesta.json()["results"]
        ]
        self.assertEqual(ids, [1])
        self.assertEqual(
            self.client.get("/api/comun/notificaciones/1/").status_code, 200
        )
        ajena = Notificacion.objects.get(numero_documento_id="1000000001")
        self.assertEqual(
            self.client.get(f"/api/comun/notificaciones/{ajena.pk}/").status_code,
            404,
        )

    def test_residente_crea_autorizacion_propia_y_no_borra_ajena(self):
        respuesta = self.client.post(
            "/api/visitas/autorizaciones/",
            {"fecha_programada": "2026-12-15", "doc_visitante": "1000000001"},
            format="json",
        )
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        self.assertEqual(respuesta.json()["doc_residente"], "1000000003")

        ajena = AutorizacionVisita.objects.create(
            fecha_programada=date(2026, 12, 16),
            doc_residente_id="1000000001",
            doc_visitante_id="1000000002",
        )
        self.assertEqual(
            self.client.delete(
                f"/api/visitas/autorizaciones/{ajena.pk}/"
            ).status_code,
            404,
        )


class ContratoModelosTests(SimpleTestCase):
    def test_tablas_y_relaciones(self):
        tablas = set()
        for etiqueta in APPS:
            for modelo in apps.get_app_config(etiqueta).get_models():
                self.assertFalse(modelo._meta.managed, modelo._meta.label)
                self.assertTrue(modelo._meta.db_table, modelo._meta.label)
                tablas.add(modelo._meta.db_table)
                for campo in modelo._meta.fields:
                    if campo.many_to_one:
                        self.assertEqual(
                            campo.remote_field.on_delete,
                            models.DO_NOTHING,
                            f"{modelo._meta.label}.{campo.name}",
                        )
        self.assertEqual(tablas, TABLAS)


class AlineacionNeonTests(SimpleTestCase):
    def test_restricciones_unicas(self):
        self.assertTrue(Pago._meta.get_field("id_registro").unique)
        self.assertTrue(Recaudo._meta.get_field("id_pago").unique)
        self.assertTrue(Recaudo._meta.get_field("id_confirmacion").unique)

    def test_tipos_de_columna(self):
        self.assertEqual(Tarifa._meta.get_field("valor_minuto").max_digits, 10)
        self.assertEqual(Persona._meta.get_field("id_rol").db_type(connection), "integer")
        self.assertEqual(
            Parqueadero._meta.get_field("id_apto_asignado").db_type(connection),
            "integer",
        )
        self.assertEqual(
            Persona._meta.get_field("tipo_documento").db_type(connection),
            "character(2)",
        )

    def test_columnas_nuevas_de_neon(self):
        self.assertIsNotNone(Notificacion._meta.get_field("fecha_creacion"))
        self.assertEqual(Turno._meta.get_field("estado").default, "Abierto")
        self.assertTrue(RegistroAcceso._meta.get_field("celda_asignada").null)


class ContratoSerializersTests(SimpleTestCase):
    def test_campos_explicitos(self):
        encontrados = 0
        for modulo in MODULOS_SERIALIZERS:
            for _, clase in inspect.getmembers(modulo, inspect.isclass):
                if not issubclass(clase, serializers.ModelSerializer):
                    continue
                if "Meta" not in clase.__dict__:
                    continue
                encontrados += 1
                self.assertNotEqual(clase.Meta.fields, "__all__", clase.__name__)
        self.assertEqual(encontrados, 25)


class RutasApiRootTests(SimpleTestCase):
    def test_nombres_unicos_y_reversibles(self):
        self.assertEqual(len(NOMBRES_API_ROOT), len(set(NOMBRES_API_ROOT)))
        for nombre in NOMBRES_API_ROOT:
            with self.subTest(nombre=nombre):
                self.assertTrue(reverse(nombre))

    def test_no_existe_api_root_generico(self):
        with self.assertRaises(NoReverseMatch):
            reverse("api-root")
