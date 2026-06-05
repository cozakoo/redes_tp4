# CFTP - Chat & File Transfer Protocol

Protocolo a nivel de aplicacion para comunicacion en tiempo real y transferencia de archivos binarios entre usuarios.

Implementacion: Servidor en C, Cliente en Python.

---

## Colaboradores

Arcos Vargas, Martin
Andres, Ariel
Cardenas, Mauricio

---

## Acerca del Proyecto

CFTP es un protocolo basado en TCP que implementa:

1. Chat en tiempo real
   - Mensajes privados (usuario a usuario)
   - Mensajes publicos (broadcast a todos)
   - Lista de usuarios conectados

2. Transferencia de archivos
   - Transferencia binaria segura
   - Fragmentacion automatica (chunks de 4096 bytes)
   - Control de integridad mediante IDs de transferencia
   - Aceptacion/rechazo de download
   - Cancelacion de transferencias en progreso

3. Multiplexacion eficiente
   - Servidor sin bloqueos (select)
   - Multiples clientes simultaneos
   - Desconexion ordenada

---

## Protocolo CFTP

Frame de cabecera (5 bytes):
- Type: 1 byte - Tipo de mensaje
- Length: 4 bytes (Big Endian) - Longitud del payload

Tipos de mensaje:
- 0x01 JOIN - Registro de usuario
- 0x02 JOIN_ACK - Respuesta de registro
- 0x03 LIST - Solicitar listado de usuarios
- 0x04 LIST_RES - Respuesta con usuarios
- 0x05 MSG - Mensaje (privado/broadcast)
- 0x06 MSG_RECV - Mensaje recibido
- 0x07 FILE_REQ - Solicitud de transferencia
- 0x08 FILE_REQ_RECV - Notificacion al receptor
- 0x09 FILE_RESP - Respuesta (aceptar/rechazar)
- 0x0A FILE_RESP_RECV - Notificacion al emisor
- 0x0B FILE_DATA - Fragmento de archivo
- 0x0C FILE_ABORT - Cancelacion
- 0x0D PING / 0x0E PONG - Control de latido

Validaciones:
- Nicknames/userNames: 31 caracteres maximo, sin espacios ni caracteres especiales
- Payload maximo: 5 MB (proteccion contra DoS)
- Transferencias: ID unico asignado por servidor

---

## Documentacion

Ver detalles completos en:
- `doc/protocolo.md` - Especificacion tecnica completa (diagramas, secuencias, estados)
- `SETUP.md` - Instrucciones de instalacion y ejecucion
- `client/README.md` - Manual del cliente Python

---

## Caracteristicas Tecnicas

Servidor (C):
- Multiplexacion con select() (no-blocking)
- Portabilidad: Windows (WINAPI) y Linux (POSIX)
- Manejo eficiente de multiples conexiones
- Validacion de entrada a nivel aplicacion

Cliente (Python):
- Threading para UI no-bloqueante
- Soporte de colores ANSI en terminal
- Manejo de transferencias concurrentes
- Persistencia de archivos con deduplicacion de nombres

---

## Informacion de Entrega

Fecha entrega: 17/06/2026
Materia: IF019 - Redes y Transmision de Datos
Institucion: UNPSJB - Facultad de Ingenieria
Sede: Puerto Madryn, Chubut, Argentina
