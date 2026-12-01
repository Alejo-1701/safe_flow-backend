from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import SAFE_METHODS, BasePermission

ADMINISTRADOR = "Administrador"
GUARDIA = "Guardia"
RESIDENTE = "Residente"
TODOS = (ADMINISTRADOR, GUARDIA, RESIDENTE)

# La base de datos puede usar "Guarda" y "Propietario"; se normalizan al rol
# equivalente de la matriz de permisos.
ALIAS_ROLES = {
    "Guarda": GUARDIA,
    "Propietario": RESIDENTE,
}


def obtener_rol(user):
    """Devuelve el nombre del rol del Perfil autenticado, o None."""
    if user is None or not getattr(user, "is_authenticated", False):
        return None
    persona = getattr(user, "doc_persona", None)
    rol = getattr(persona, "id_rol", None)
    nombre = getattr(rol, "nombre_rol", None)
    return ALIAS_ROLES.get(nombre, nombre)


class PermisoRoles(BasePermission):
    """Permiso por rol con reglas generales y excepciones por acción o método.

    - roles_lectura: roles con acceso a métodos seguros (GET, HEAD, OPTIONS).
    - roles_escritura: roles con acceso a métodos de escritura.
    - roles_por_metodo: excepciones por verbo HTTP, por ejemplo {"POST": TODOS}.
    - roles_por_accion: excepciones por action de DRF, por ejemplo {"ingreso": (GUARDIA,)}.
    """

    roles_lectura = ()
    roles_escritura = ()
    roles_por_metodo = {}
    roles_por_accion = {}

    def has_permission(self, request, view):
        rol = obtener_rol(request.user)
        if rol is None:
            return False

        accion = getattr(view, "action", None)
        if accion in self.roles_por_accion:
            return rol in self.roles_por_accion[accion]

        if request.method in self.roles_por_metodo:
            return rol in self.roles_por_metodo[request.method]

        permitidos = (
            self.roles_lectura
            if request.method in SAFE_METHODS
            else self.roles_escritura
        )
        return rol in permitidos


class SoloAdministrador(PermisoRoles):
    roles_lectura = (ADMINISTRADOR,)
    roles_escritura = (ADMINISTRADOR,)


class AdministradorYGuardia(PermisoRoles):
    roles_lectura = (ADMINISTRADOR, GUARDIA)
    roles_escritura = (ADMINISTRADOR, GUARDIA)


class AccesosPermiso(PermisoRoles):
    roles_lectura = TODOS
    roles_escritura = (ADMINISTRADOR, GUARDIA)


class VehiculosPermiso(PermisoRoles):
    roles_lectura = TODOS
    roles_escritura = (ADMINISTRADOR, RESIDENTE)


class InfraestructuraLectura(PermisoRoles):
    roles_lectura = TODOS
    roles_escritura = (ADMINISTRADOR,)


class VisitasPermiso(PermisoRoles):
    roles_lectura = TODOS
    roles_escritura = TODOS


class SolicitudesPermiso(PermisoRoles):
    roles_lectura = TODOS
    roles_escritura = (ADMINISTRADOR, GUARDIA)
    roles_por_metodo = {"POST": TODOS}


class NotificacionesPermiso(PermisoRoles):
    roles_lectura = TODOS
    roles_escritura = (ADMINISTRADOR, GUARDIA)


class ScopingResidenteMixin:
    """Limita al rol Residente a los registros de su propia persona.

    Las vistas deben llamar a `filtrar_por_rol` al final de su `get_queryset`
    y definir `campo_propietario` (lookup de filtro) y, si el residente puede
    crear o editar, `campo_propietario_escritura` (nombre del campo del serializer).
    """

    campo_propietario = None
    campo_propietario_escritura = None

    def es_residente(self):
        return obtener_rol(getattr(self.request, "user", None)) == RESIDENTE

    def filtrar_por_rol(self, queryset):
        if self.es_residente() and self.campo_propietario:
            return queryset.filter(
                **{self.campo_propietario: self.request.user.doc_persona_id}
            )
        return queryset

    def get_serializer(self, *args, **kwargs):
        serializer = super().get_serializer(*args, **kwargs)
        campo = self.campo_propietario_escritura
        if not campo or not self.es_residente():
            return serializer
        fields = getattr(serializer, "fields", None)
        if fields is None and hasattr(serializer, "child"):
            fields = serializer.child.fields
        if fields and campo in fields:
            fields[campo].required = False
        return serializer

    def _validar_propietario(self, serializer, mensaje):
        campo = self.campo_propietario_escritura
        if not campo or not self.es_residente():
            return
        enviado = serializer.validated_data.get(campo)
        if enviado is None:
            return
        valor = getattr(enviado, "pk", enviado)
        if str(valor) != str(self.request.user.doc_persona_id):
            raise PermissionDenied(mensaje)

    def perform_create(self, serializer):
        campo = self.campo_propietario_escritura
        if campo and self.es_residente():
            self._validar_propietario(
                serializer, "Solo puede registrar datos de su propia persona."
            )
            serializer.validated_data.pop(campo, None)
            serializer.validated_data[f"{campo}_id"] = (
                self.request.user.doc_persona_id
            )
        super().perform_create(serializer)

    def perform_update(self, serializer):
        campo = self.campo_propietario_escritura
        if campo and self.es_residente():
            self._validar_propietario(
                serializer, "Solo puede modificar datos de su propia persona."
            )
            serializer.validated_data.pop(campo, None)
        super().perform_update(serializer)
