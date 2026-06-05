#ifndef PROTOCOL_H
#define PROTOCOL_H

#include <stdint.h>

#define PORT_DEFAULT 8888
#define MAX_NICKNAME 32
#define MAX_MESSAGE 1024
#define FILE_CHUNK_SIZE 4096

// Códigos de tipo de mensaje CFTP
#define TYPE_JOIN             0x01
#define TYPE_JOIN_ACK         0x02
#define TYPE_LIST             0x03
#define TYPE_LIST_RES         0x04
#define TYPE_MSG              0x05
#define TYPE_MSG_RECV         0x06
#define TYPE_FILE_REQ         0x07
#define TYPE_FILE_REQ_RECV    0x08
#define TYPE_FILE_RESP        0x09
#define TYPE_FILE_RESP_RECV   0x0A
#define TYPE_FILE_DATA        0x0B
#define TYPE_FILE_ABORT       0x0C
#define TYPE_PING             0x0D
#define TYPE_PONG             0x0E

// Códigos de estado para JOIN_ACK
#define JOIN_SUCCESS          0x00
#define JOIN_ERR_DUPLICATE    0x01
#define JOIN_ERR_INVALID      0x02
#define JOIN_ERR_FULL         0x03

// Asegurar alineación de 1 byte para transmisión de red
#pragma pack(push, 1)

// Estructura de cabecera fija de 5 bytes
struct cftp_header {
    uint8_t type;       // Tipo de mensaje (1 byte)
    uint32_t length;    // Longitud del payload (4 bytes en Network Byte Order)
};

#pragma pack(pop)

#endif // PROTOCOL_H
