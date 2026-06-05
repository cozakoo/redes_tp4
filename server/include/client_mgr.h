#ifndef CLIENT_MGR_H
#define CLIENT_MGR_H

#include "portable_socket.h"
#include "protocol.h"

#define MAX_CLIENTS 32

typedef struct {
    socket_t socket;
    char nickname[MAX_NICKNAME];
    int registered;  // 0 = Conectado pero sin registrar nick, 1 = Registrado
    struct sockaddr_in addr;
} cftp_client_t;

// Inicializa el gestor de clientes
void client_mgr_init(void);

// Agrega una nueva conexión de socket (aún no registrado)
int client_mgr_add(socket_t sock, struct sockaddr_in addr);

// Remueve un cliente por su socket
void client_mgr_remove(socket_t sock);

// Obtiene un cliente por su socket
cftp_client_t* client_mgr_get_by_socket(socket_t sock);

// Obtiene un cliente por su nickname (busca solo entre registrados)
cftp_client_t* client_mgr_get_by_nickname(const char* nickname);

// Registra el nickname de un socket. Retorna JOIN_SUCCESS o código de error
int client_mgr_register(socket_t sock, const char* nickname, char* err_msg, int err_msg_len);

// Llena un array con punteros a todos los clientes registrados. Retorna la cantidad
int client_mgr_get_registered(cftp_client_t* list[], int max_list);

#endif // CLIENT_MGR_H
