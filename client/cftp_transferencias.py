"""
Gestion de Transferencias de Archivos - Upload/Download

Modulo para manejar transferencias bidireccionales de archivos.
Mantiene un registro de las transferencias activas y proporciona
funciones para leer/escribir fragmentos.
"""

import os
import struct
import threading
import time
from cftp_protocolo import enviar_paquete, TIPO_ARCHIVO_DATA, TIPO_ARCHIVO_ABORT, TAMANIO_CHUNK


class GestorTransferencias:
    """
    Mantiene un registro de todas las transferencias activas
    (descargas y subidas en progreso).
    """

    def __init__(self, carpeta_descargas="descargas"):
        self.carpeta_descargas = carpeta_descargas
        self.transferencias_activas = {}
        self.bloqueo = threading.Lock()

        # Crear carpeta de descargas si no existe
        os.makedirs(carpeta_descargas, exist_ok=True)

    def agregar_transferencia(self, id_trans, tipo, nombre_archivo, tamanio,
                             usuario_remoto=None, ruta_local=None, archivo_obj=None):
        """
        Registra una nueva transferencia.

        Args:
            id_trans: ID asignado por el servidor
            tipo: "subida" o "descarga"
            nombre_archivo: Nombre del archivo
            tamanio: Tamanio total en bytes
            usuario_remoto: Nombre del otro usuario
            ruta_local: Ruta del archivo local (para subidas)
            archivo_obj: Archivo abierto (para descargas)
        """
        with self.bloqueo:
            self.transferencias_activas[id_trans] = {
                "tipo": tipo,
                "nombre": nombre_archivo,
                "tamanio": tamanio,
                "transferido": 0,
                "usuario": usuario_remoto,
                "ruta": ruta_local,
                "archivo": archivo_obj,
            }

    def obtener_transferencia(self, id_trans):
        """Obtiene informacion de una transferencia"""
        with self.bloqueo:
            return self.transferencias_activas.get(id_trans)

    def actualizar_progreso(self, id_trans, bytes_transferidos):
        """Actualiza cuantos bytes se han transferido hasta ahora"""
        with self.bloqueo:
            if id_trans in self.transferencias_activas:
                self.transferencias_activas[id_trans]["transferido"] = bytes_transferidos

    def remover_transferencia(self, id_trans):
        """Quita una transferencia del registro"""
        with self.bloqueo:
            return self.transferencias_activas.pop(id_trans, None)

    def listar_activas(self):
        """Devuelve lista de todas las transferencias activas"""
        with self.bloqueo:
            return list(self.transferencias_activas.values())

    def generar_nombre_unico(self, nombre_archivo):
        """
        Si el archivo ya existe, genera un nombre unico agregando _1, _2, etc.

        Ej: documento.pdf -> documento_1.pdf -> documento_2.pdf
        """
        ruta_completa = os.path.join(self.carpeta_descargas, nombre_archivo)

        if not os.path.exists(ruta_completa):
            return ruta_completa

        base, extension = os.path.splitext(nombre_archivo)
        contador = 1

        while True:
            nuevo_nombre = f"{base}_{contador}{extension}"
            ruta_completa = os.path.join(self.carpeta_descargas, nuevo_nombre)
            if not os.path.exists(ruta_completa):
                return ruta_completa
            contador += 1


def tarea_subida(socket_conexion, id_transferencia, ruta_archivo,
                 gestor_transferencias, callback_error):
    """
    Se ejecuta en un thread separado para subir un archivo.

    Lee el archivo local en fragmentos de 4096 bytes y los envia al servidor.

    Args:
        socket_conexion: Socket conectado
        id_transferencia: ID asignado por servidor
        ruta_archivo: Ruta del archivo local
        gestor_transferencias: Instancia de GestorTransferencias
        callback_error: Funcion a llamar si hay error
    """
    try:
        tamanio_archivo = os.path.getsize(ruta_archivo)
        nombre_archivo = os.path.basename(ruta_archivo)

        bytes_enviados = 0
        with open(ruta_archivo, "rb") as archivo:
            while True:
                fragmento = archivo.read(TAMANIO_CHUNK)
                if not fragmento:
                    break

                # Verificar si fue abortada mientras leamos
                if gestor_transferencias.obtener_transferencia(id_transferencia) is None:
                    return

                payload = struct.pack("!I", id_transferencia) + fragmento

                if not enviar_paquete(socket_conexion, TIPO_ARCHIVO_DATA, payload):
                    break

                bytes_enviados += len(fragmento)
                gestor_transferencias.actualizar_progreso(id_transferencia, bytes_enviados)

                # Pequeno retardo para no saturar la conexion
                time.sleep(0.001)

        gestor_transferencias.remover_transferencia(id_transferencia)

    except Exception as error:
        callback_error(id_transferencia, f"Error al leer archivo: {error}")
        gestor_transferencias.remover_transferencia(id_transferencia)


def procesar_fragmento_descarga(id_transferencia, fragmento,
                                gestor_transferencias, callback_error):
    """
    Procesa un fragmento recibido de una descarga.

    Escribe el fragmento en el archivo local.

    Args:
        id_transferencia: ID de la transferencia
        fragmento: Bytes recibidos
        gestor_transferencias: Instancia de GestorTransferencias
        callback_error: Funcion a llamar si hay error

    Returns:
        True si la descarga se completo, False si sigue en progreso
    """
    info_transferencia = gestor_transferencias.obtener_transferencia(id_transferencia)

    if not info_transferencia or info_transferencia["tipo"] != "descarga":
        return False

    try:
        # Si es el primer fragmento, crear el archivo
        if info_transferencia["archivo"] is None:
            ruta = gestor_transferencias.generar_nombre_unico(info_transferencia["nombre"])
            info_transferencia["archivo"] = open(ruta, "wb")
            info_transferencia["ruta"] = ruta

        # Escribir fragmento en el archivo
        info_transferencia["archivo"].write(fragmento)
        transferido = info_transferencia["transferido"] + len(fragmento)
        gestor_transferencias.actualizar_progreso(id_transferencia, transferido)

        # Verificar si ya se completo
        if transferido >= info_transferencia["tamanio"]:
            info_transferencia["archivo"].close()
            return True  # Completado

        return False  # Sigue en progreso

    except Exception as error:
        if info_transferencia["archivo"]:
            info_transferencia["archivo"].close()
        callback_error(id_transferencia, f"Error al escribir: {error}")
        gestor_transferencias.remover_transferencia(id_transferencia)
        return False


def abortar_transferencia(id_transferencia, gestor_transferencias):
    """
    Cancela una transferencia activa y limpia los recursos.

    Si es una descarga parcial, elimina el archivo incompleto.

    Args:
        id_transferencia: ID de la transferencia
        gestor_transferencias: Instancia de GestorTransferencias

    Returns:
        Informacion de la transferencia abortada, o None si no existia
    """
    info_transferencia = gestor_transferencias.remover_transferencia(id_transferencia)

    if info_transferencia and info_transferencia["archivo"]:
        info_transferencia["archivo"].close()

        # Borrar archivo incompleto si es descarga
        if info_transferencia["tipo"] == "descarga" and "ruta" in info_transferencia:
            try:
                os.remove(info_transferencia["ruta"])
            except:
                pass

    return info_transferencia
