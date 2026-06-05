# Especificación Técnica del Protocolo CFTP (Chat & File Transfer Protocol)

El protocolo **CFTP** es un protocolo a nivel de aplicación diseñado para facilitar la comunicación en tiempo real (mensajes de chat) y la transferencia confiable de archivos binarios entre usuarios. CFTP opera bajo el modelo **cliente-servidor** utilizando **TCP** como protocolo de la capa de transporte para garantizar la entrega ordenada, libre de errores y confiable de la información.

---

## 1. Modelo de Arquitectura

El sistema se compone de múltiples clientes y un servidor central coordinadores:
- **Servidor:** Mantiene un socket pasivo de escucha, registra a los clientes mediante un *nickname* único, multiplexa las conexiones y actúa como intermediario para el ruteo de mensajes y retransmisión de fragmentos de archivos.
- **Clientes:** Establecen una única conexión TCP persistente hacia el servidor. Todos los comandos de control, mensajes de chat y fragmentos de archivos se multiplexan sobre esta misma conexión TCP.

```mermaid
sequenceDiagram
    participant Cliente A
    participant Servidor
    participant Cliente B

    Cliente A->>Servidor: Conexión TCP
    Cliente B->>Servidor: Conexión TCP
    Cliente A->>Servidor: JOIN (Ariel)
    Servidor-->>Cliente A: JOIN_ACK (Success)
    Cliente B->>Servidor: JOIN (Martin)
    Servidor-->>Cliente B: JOIN_ACK (Success)
    
    Note over Cliente A, Cliente B: Sesión Establecida
```

---

## 2. Formato de la Trama (Framing)

Para evitar el problema de delimitación de mensajes inherente a la naturaleza orientada a flujos de TCP (donde no hay límites de registro nativos), CFTP utiliza una cabecera de tamaño fijo basada en **longitud prefijada** (Length-Prefixed Framing).

Cada trama CFTP consta de una **cabecera de 5 bytes** seguida de un **cuerpo de datos (payload) de tamaño variable**.

```text
 0                   1                   2                   3
 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|   Type (8b)   |                 Length (32b)                  |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                                                               |
|                        Payload (Bytes...)                     |
|                                                               |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
```

### Campos de la Cabecera:
1. **Type (1 byte / uint8_t):** Define la operación o tipo de mensaje.
2. **Length (4 bytes / uint32_t):** Especifica la longitud en bytes del payload que sigue inmediatamente a la cabecera. Codificado en **Network Byte Order** (Big Endian). Si un mensaje no contiene payload, este campo se establece en `0`.

---

## 3. Tipos de Mensajes e Interacciones

A continuación se detallan los códigos de tipo de mensaje (`Type`) y el formato esperado de su `Payload`.

### 0x01: JOIN (Cliente $\rightarrow$ Servidor)
Solicitud de registro de un usuario en el servidor.
- **Payload:** `nickname` (string de tamaño variable, longitud = `Length`). Debe ser una cadena ASCII de entre 1 y 31 caracteres, terminada en un byte nulo (`\0`).
- **Restricción:** No puede contener caracteres especiales ni espacios.

### 0x02: JOIN_ACK (Servidor $\rightarrow$ Cliente)
Respuesta del servidor a la solicitud de registro.
- **Payload:**
  - `status` (1 byte, uint8_t): 
    - `0`: Éxito.
    - `1`: Nickname en uso.
    - `2`: Nickname inválido (caracteres no permitidos o longitud incorrecta).
    - `3`: Servidor lleno.
  - `mensaje` (string de tamaño variable, longitud = `Length - 1`): Texto explicativo legible por humanos (por ejemplo, "Registro exitoso", "El nombre de usuario ya está ocupado").

### 0x03: LIST (Cliente $\rightarrow$ Servidor)
Solicitud para obtener el listado de usuarios conectados.
- **Payload:** Vacío (`Length = 0`).

### 0x04: LIST_RES (Servidor $\rightarrow$ Cliente)
Respuesta del servidor con el listado de usuarios.
- **Payload:**
  - `num_users` (4 bytes, uint32_t, Big Endian): Cantidad de usuarios en la lista.
  - `nicknames` (variable): Concatenación de nombres de usuario. Cada nombre de usuario ocupa exactamente **32 bytes fijos** (rellenos con bytes nulos `\0` al final).
  - *Tamaño total del payload:* $4 + (32 \times \text{num\_users})$ bytes.

### 0x05: MSG (Cliente $\rightarrow$ Servidor)
Mensaje de chat enviado por un cliente.
- **Payload:**
  - `dest_nickname` (32 bytes fijos): Nombre del destinatario del mensaje (relleno con nulos `\0`). Si este campo está relleno completamente de ceros (`\0`), el servidor interpretará el mensaje como **público (Broadcast)** y lo enviará a todos los clientes.
  - `message_text` (variable): Contenido textual del mensaje (hasta 1024 bytes).

### 0x06: MSG_RECV (Servidor $\rightarrow$ Cliente)
Mensaje de chat entregado por el servidor al destinatario final.
- **Payload:**
  - `src_nickname` (32 bytes fijos): Nickname del emisor original (relleno con nulos).
  - `is_private` (1 byte, uint8_t): `1` si el mensaje fue enviado por privado; `0` si fue un mensaje público (broadcast).
  - `message_text` (variable): Texto del mensaje.

### 0x07: FILE_REQ (Cliente $\rightarrow$ Servidor)
Solicitud para iniciar el envío de un archivo hacia otro usuario.
- **Payload:**
  - `dest_nickname` (32 bytes fijos): Nickname del destinatario (relleno con nulos).
  - `filesize` (8 bytes, uint64_t, Big Endian): Tamaño total del archivo en bytes.
  - `filename` (variable): Nombre del archivo (ej. `documento.pdf`). Longitud igual a `Length - 40` bytes.

### 0x08: FILE_REQ_RECV (Servidor $\rightarrow$ Cliente)
Notificación al destinatario sobre una oferta de archivo entrante.
- **Payload:**
  - `transfer_id` (4 bytes, uint32_t, Big Endian): Identificador único de transferencia asignado por el servidor.
  - `src_nickname` (32 bytes fijos): Nickname del emisor que ofrece el archivo.
  - `filesize` (8 bytes, uint64_t, Big Endian): Tamaño del archivo.
  - `filename` (variable): Nombre del archivo. Longitud igual a `Length - 44` bytes.

### 0x09: FILE_RESP (Cliente $\rightarrow$ Servidor)
Aceptación o rechazo del archivo por parte del destinatario.
- **Payload:**
  - `transfer_id` (4 bytes, uint32_t, Big Endian): ID de transferencia recibido.
  - `accepted` (1 byte, uint8_t): `1` para aceptar la transferencia, `0` para rechazarla.

### 0x0A: FILE_RESP_RECV (Servidor $\rightarrow$ Cliente)
Notificación al emisor original sobre la decisión del destinatario.
- **Payload:**
  - `transfer_id` (4 bytes, uint32_t, Big Endian): ID de transferencia.
  - `accepted` (1 byte, uint8_t): `1` si fue aceptado, `0` si fue rechazado.

### 0x0B: FILE_DATA (Cliente $\rightarrow$ Servidor / Servidor $\rightarrow$ Cliente)
Trama que contiene un fragmento binario de los datos del archivo en curso.
- **Payload:**
  - `transfer_id` (4 bytes, uint32_t, Big Endian): ID de la transferencia activa.
  - `chunk_data` (variable): Bloque de datos binarios del archivo (máximo 4096 bytes por trama).
  - *Tamaño total de la trama:* 5 bytes de cabecera + 4 bytes de ID + tamaño del fragmento.

### 0x0C: FILE_ABORT (Cualquiera $\rightarrow$ Cualquiera)
Señal de aborto de la transferencia en caso de errores en la lectura/escritura de archivos o por desconexión de alguna de las partes.
- **Payload:**
  - `transfer_id` (4 bytes, uint32_t, Big Endian): ID de la transferencia.
  - `reason` (variable): Cadena de texto que indica el motivo de la cancelación.

### 0x0D: PING y 0x0E: PONG (Ambos)
Mensajes de control de latido para mantener activa la conexión en redes con *timeouts* agresivos y verificar el estado del canal.
- **Payload:** Vacío (`Length = 0`).

---

## 4. Flujos y Máquinas de Estado

### A. Secuencia de Mensajería de Chat (Mensaje Privado)
```mermaid
sequenceDiagram
    participant A as Cliente Emisor (Ariel)
    participant S as Servidor Central
    participant B as Cliente Receptor (Martin)

    A->>S: MSG (dest: "Martin", text: "Hola!")
    Note over S: Valida que "Martin" esté conectado
    S->>B: MSG_RECV (src: "Ariel", is_private: 1, text: "Hola!")
```

### B. Secuencia de Transferencia de Archivos (Exitoso)
```mermaid
sequenceDiagram
    participant A as Emisor (Ariel)
    participant S as Servidor Central
    participant B as Receptor (Martin)

    Note over A: Elige archivo (10 KB)
    A->>S: FILE_REQ (dest: "Martin", size: 10240, name: "tp4.zip")
    Note over S: Registra Transferencia Pendiente<br/>ID: 42
    S->>B: FILE_REQ_RECV (id: 42, src: "Ariel", size: 10240, name: "tp4.zip")
    
    Note over B: Pregunta al usuario si acepta
    B->>S: FILE_RESP (id: 42, accepted: 1)
    S->>A: FILE_RESP_RECV (id: 42, accepted: 1)
    
    Note over A: Lee archivo y fragmenta en bloques
    A->>S: FILE_DATA (id: 42, chunk 1: 4096 bytes)
    S->>B: FILE_DATA (id: 42, chunk 1: 4096 bytes)
    
    A->>S: FILE_DATA (id: 42, chunk 2: 4096 bytes)
    S->>B: FILE_DATA (id: 42, chunk 2: 4096 bytes)
    
    A->>S: FILE_DATA (id: 42, chunk 3: 2048 bytes)
    S->>B: FILE_DATA (id: 42, chunk 3: 2048 bytes)
    
    Note over S: bytes_transferred == filesize<br/>Limpia ID 42
    Note over B: Cierra y guarda el archivo
```

### C. Secuencia de Cancelación / Aborto
Si cualquiera de los clientes se desconecta abruptamente, o hay un error en disco durante la transferencia activa, se dispara la cancelación:
```mermaid
sequenceDiagram
    participant A as Emisor (Ariel)
    participant S as Servidor Central
    participant B as Receptor (Martin)

    A->>S: FILE_DATA (id: 42, chunk 1)
    S->>B: FILE_DATA (id: 42, chunk 1)
    
    Note over B: Error de espacio en disco / Escritura fallida
    B->>S: FILE_ABORT (id: 42, reason: "Disk Write Error")
    Note over S: Libera transferencia 42
    S->>A: FILE_ABORT (id: 42, reason: "Receptor abortó: Disk Write Error")
```

---

## 5. Manejo de Errores a Nivel de Aplicación

1. **Nickname Duplicado en Registro (`JOIN`):**
   Si el nickname solicitado ya está en uso por otra conexión activa, el servidor retorna un `JOIN_ACK` con status `1` ("Nombre en uso"). El socket permanece abierto, pero el cliente no se considera registrado y debe reintentar con otro nombre antes de poder enviar cualquier otro tipo de trama. El servidor descartará cualquier mensaje que no sea `JOIN` proveniente de un socket no registrado.
   
2. **Mensaje a Usuario Inexistente (`MSG`):**
   Si un cliente envía un mensaje privado (`MSG`) a un destinatario que no está registrado o se desconectó, el servidor responde con un mensaje del sistema (`MSG_RECV`) cuyo emisor original se identifica como `[SYSTEM]` con el texto: `"Error: El usuario destinatario no está conectado"`.

3. **Receptor Desconectado a Mitad de Transferencia:**
   Si el receptor de un archivo se desconecta mientras se está transmitiendo un archivo, el servidor envía de inmediato un `FILE_ABORT` al emisor indicando `"El receptor se ha desconectado"`, interrumpiendo la lectura y liberando recursos.
