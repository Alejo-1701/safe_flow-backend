from config.test_helpers import APITestCaseBase

APARTAMENTOS = "/api/infraestructura/apartamentos/"
PARQUEADEROS = "/api/infraestructura/parqueaderos/"
ASAMBLEAS = "/api/infraestructura/asambleas/"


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
