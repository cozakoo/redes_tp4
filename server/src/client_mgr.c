#include "../include/client_mgr.h"
#include <string.h>
#include <ctype.h>
#include <stdio.h>

static cftp_client_t clients[MAX_CLIENTS];

void client_mgr_init(void) {
    for (int i = 0; i < MAX_CLIENTS; i++) {
        clients[i].socket = INVALID_SOCKET_VAL;
        clients[i].registered = 0;
        memset(clients[i].nickname, 0, MAX_NICKNAME);
    }
}   

int client_mgr_add(socket_t sock, struct sockaddr_in addr) {
    for (int i = 0; i < MAX_CLIENTS; i++) {
        if (clients[i].socket == INVALID_SOCKET_VAL) {
            clients[i].socket = sock;
            clients[i].registered = 0;
            clients[i].addr = addr;
            memset(clients[i].nickname, 0, MAX_NICKNAME);
            return 1; // Agregado
        }
    }
    return 0; // Servidor lleno
}

void client_mgr_remove(socket_t sock) {
    for (int i = 0; i < MAX_CLIENTS; i++) {
        if (clients[i].socket == sock) {
            clients[i].socket = INVALID_SOCKET_VAL;
            clients[i].registered = 0;
            memset(clients[i].nickname, 0, MAX_NICKNAME);
            break;
        }
    }
}

cftp_client_t* client_mgr_get_by_socket(socket_t sock) {
    for (int i = 0; i < MAX_CLIENTS; i++) {
        if (clients[i].socket == sock) {
            return &clients[i];
        }
    }
    return NULL;
}

cftp_client_t* client_mgr_get_by_nickname(const char* nickname) {
    for (int i = 0; i < MAX_CLIENTS; i++) {
        if (clients[i].socket != INVALID_SOCKET_VAL && clients[i].registered) {
            if (strcmp(clients[i].nickname, nickname) == 0) {
                return &clients[i];
            }
        }
    }
    return NULL;
}

static int is_valid_nickname(const char* nickname) {
    int len = strlen(nickname);
    if (len < 1 || len >= MAX_NICKNAME) return 0;
    
    // Permitir letras, números y algunos caracteres limpios (ej: guiones)
    for (int i = 0; i < len; i++) {
        char c = nickname[i];
        if (!isalnum(c) && c != '_' && c != '-') {
            return 0;
        }
    }
    return 1;
}

int client_mgr_register(socket_t sock, const char* nickname, char* err_msg, int err_msg_len) {
    cftp_client_t* client = client_mgr_get_by_socket(sock);
    if (!client) {
        snprintf(err_msg, err_msg_len, "Conexión inválida.");
        return JOIN_ERR_INVALID;
    }
    
    // Validar formato
    if (!is_valid_nickname(nickname)) {
        snprintf(err_msg, err_msg_len, "Nickname inválido (solo letras, números, _ y -; máx 31 chars).");
        return JOIN_ERR_INVALID;
    }
    
    // Validar que no exista
    cftp_client_t* existing = client_mgr_get_by_nickname(nickname);
    if (existing && existing->socket != sock) {
        snprintf(err_msg, err_msg_len, "El nickname '%s' ya está en uso.", nickname);
        return JOIN_ERR_DUPLICATE;
    }
    
    // Registrar
    strncpy(client->nickname, nickname, MAX_NICKNAME - 1);
    client->nickname[MAX_NICKNAME - 1] = '\0';
    client->registered = 1;
    snprintf(err_msg, err_msg_len, "Registro exitoso.");
    
    return JOIN_SUCCESS;
}

int client_mgr_get_registered(cftp_client_t* list[], int max_list) {
    int count = 0;
    for (int i = 0; i < MAX_CLIENTS; i++) {
        if (clients[i].socket != INVALID_SOCKET_VAL && clients[i].registered) {
            if (count < max_list) {
                list[count++] = &clients[i];
            } else {
                break;
            }
        }
    }
    return count;
}
