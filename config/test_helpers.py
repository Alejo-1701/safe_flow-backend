from rest_framework.test import APITestCase

RUTAS_CRUD = (
    "/api/vehiculos/",
    "/api/comun/notificaciones/",
    "/api/comun/notificacion-estados/",
    "/api/usuarios/perfiles/",
    "/api/personas/roles/",
    "/api/personas/empresas/",
    "/api/personas/personas/",
    "/api/personas/telefonos/",
    "/api/personas/correos/",
    "/api/personas/administradores/",
    "/api/personas/guardias/",
    "/api/personas/residentes/",
    "/api/infraestructura/apartamentos/",
    "/api/infraestructura/parqueaderos/",
)


class APITestCaseBase(APITestCase):
    def comprobar_get(self, ruta):
        respuesta = self.client.get(ruta)
        self.assertEqual(respuesta.status_code, 200, respuesta.content)

    def ciclo_crud(self, caso):
        url = caso["url"]
        respuesta = self.client.post(url, caso["crear"](), format="json")
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        pk = respuesta.json()[caso["pk"]]
        detalle = f"{url}{pk}/"

        respuesta = self.client.get(detalle)
        self.assertEqual(respuesta.status_code, 200, respuesta.content)

        respuesta = self.client.put(detalle, caso["actualizar"](pk), format="json")
        self.assertEqual(respuesta.status_code, 200, respuesta.content)

        respuesta = self.client.patch(detalle, caso["parchear"], format="json")
        self.assertEqual(respuesta.status_code, 200, respuesta.content)

        respuesta = self.client.delete(detalle)
        self.assertEqual(respuesta.status_code, 204, respuesta.content)
