from config.test_helpers import APITestCaseBase

URL = "/api/vehiculos/"


class VehiculoCRUDTests(APITestCaseBase):
    def test_ciclo_crud(self):
        respuesta = self.client.post(
            URL,
            {
                "placa": "XYZ987",
                "numero_chasis": "CHS-9999",
                "tipo": "Moto",
                "linea": "Yamaha",
                "modelo": 2024,
                "cilindraje": 150,
                "color": "Rojo",
                "servicio": "Particular",
                "clase_vehiculo": "Motocicleta",
                "doc_propietario": "1000000001",
            },
            format="json",
        )
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        self.assertEqual(respuesta.json()["placa"], "XYZ987")

        detalle = f"{URL}XYZ987/"
        self.comprobar_get(detalle)

        respuesta = self.client.put(
            detalle,
            {
                "placa": "XYZ987",
                "numero_chasis": "CHS-9999",
                "tipo": "Moto",
                "linea": "Yamaha FZ",
                "modelo": 2025,
                "cilindraje": 150,
                "color": "Azul",
                "servicio": "Particular",
                "clase_vehiculo": "Motocicleta",
                "doc_propietario": "1000000001",
            },
            format="json",
        )
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        self.assertEqual(respuesta.json()["linea"], "Yamaha FZ")

        respuesta = self.client.patch(detalle, {"color": "Negro"}, format="json")
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        self.assertEqual(respuesta.json()["color"], "Negro")

        respuesta = self.client.delete(detalle)
        self.assertEqual(respuesta.status_code, 204, respuesta.content)

    def test_filtro_por_propietario(self):
        respuesta = self.client.get(URL, {"doc_propietario": "1000000003"})
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual([item["placa"] for item in respuesta.json()["results"]], ["ABC123"])

    def test_filtro_por_tipo(self):
        respuesta = self.client.get(URL, {"tipo": "carro"})
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(len(respuesta.json()["results"]), 1)

    def test_eliminar_vehiculo_con_registros_devuelve_409(self):
        respuesta = self.client.delete(f"{URL}ABC123/")
        self.assertEqual(respuesta.status_code, 409, respuesta.content)
